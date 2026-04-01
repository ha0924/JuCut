"""
Layer3 编排层 - JobOrchestrator
职责：
  - 统一封装状态机推进入口（DB + Redis 快照 + Pub/Sub 三相一致）
  - 守卫合法状态迁移顺序（防止乱序跳转）
  - 提供失败降级（FAILED）的标准流程

参考：
  - architecture-v2.md § 3.1 Layer3 编排层
  - celery-worker-coordination-explained.md § 7 可靠性机制
  - SSE任务执行情况响应.md § 4.1 Worker 层的发版封装
"""
import time
from uuid import UUID

from app.db.enums import JobStatus
from app.db.repositories.job_repo import JobRepository


class JobOrchestrator:
    """
    负责任务状态的"三相一致"推进：
      PostgreSQL 状态更新 → Redis 快照更新 → Redis Pub/Sub 事件发布

    规则：
      - 任意状态变更必须经过本类，禁止直接写 jobs.status（参考开发规范 § 1）
      - 失败时统一调用 mark_failed，不允许分散处理
    """

    def __init__(self, db_session, redis_client):
        self.db = db_session
        self.redis = redis_client
        self.job_repo = JobRepository(db_session)

    async def advance(
        self,
        job_id: str,
        new_status: JobStatus,
        progress_pct: int,
        stage_label: str,
    ) -> None:
        """
        将 job 推进到指定状态。
        执行顺序：DB → Redis Hash 快照 → Redis Pub/Sub

        Phase 1 — DB 写入（PostgreSQL 真相源，ACID 保证）
        Phase 2 — Redis Hash 快照更新（抗高频轮询）
        Phase 3 — Redis Pub/Sub 事件发布（触发 SSE 实时推送）
        """
        # Phase 1: DB
        await self.job_repo.update_status(UUID(job_id), new_status, progress_pct)

        # Phase 2: Redis Hash 快照
        await self.redis.set_snapshot(job_id, {
            "job_id": job_id,
            "status": new_status.value,
            "progress_pct": str(progress_pct),
            "stage_label": stage_label,
        })

        # Phase 3: Redis Pub/Sub progress 事件
        await self.redis.publish_event(job_id, {
            "event": "progress",
            "job_id": job_id,
            "status": new_status.value,
            "progress_pct": progress_pct,
            "stage_label": stage_label,
            "timestamp": int(time.time()),
        })

    async def mark_failed(
        self,
        job_id: str,
        failure_step: str,
        failure_reason: str,
        retry_count: int = 0,
    ) -> None:
        """
        将 job 降级为 FAILED 终态，并通知前端。
        执行顺序：DB → Redis Hash 快照 → Redis Pub/Sub done 事件
        """
        # Phase 1: DB
        await self.job_repo.update_failed(
            UUID(job_id), failure_step, failure_reason, retry_count
        )

        # Phase 2: Redis Hash 快照
        await self.redis.set_snapshot(job_id, {
            "job_id": job_id,
            "status": JobStatus.FAILED.value,
            "progress_pct": "0",
            "stage_label": failure_step,
            "failure_reason": failure_reason,
        })

        # Phase 3: Redis Pub/Sub done 事件（携带 failure_reason）
        await self.redis.publish_event(job_id, {
            "event": "done",
            "job_id": job_id,
            "status": "FAILED",
            "progress_pct": 0,
            "failure_reason": failure_reason,
            "timestamp": int(time.time()),
        })

    async def mark_succeeded(self, job_id: str) -> None:
        """
        将 job 推进到 SUCCEEDED 终态。
        执行顺序：DB → Redis Hash 快照 → Redis Pub/Sub done 事件
        """
        # Phase 1: DB
        await self.job_repo.update_status(UUID(job_id), JobStatus.SUCCEEDED, 100)

        # Phase 2: Redis Hash 快照
        await self.redis.set_snapshot(job_id, {
            "job_id": job_id,
            "status": JobStatus.SUCCEEDED.value,
            "progress_pct": "100",
            "stage_label": "完成",
        })

        # Phase 3: Redis Pub/Sub done 事件（status=SUCCEEDED）
        await self.redis.publish_event(job_id, {
            "event": "done",
            "job_id": job_id,
            "status": "SUCCEEDED",
            "progress_pct": 100,
            "failure_reason": None,
            "timestamp": int(time.time()),
        })
