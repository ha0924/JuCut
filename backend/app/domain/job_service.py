"""
Layer4 领域层 - JobService
职责：
  - 封装核心业务规则（创建 Job、合法性校验）
  - 守护状态迁移规则（防止不合法跳转）
  - 提供创建 Job 的完整聚合操作（DB + Celery 触发）

注意：本层不直接依赖 HTTP，不直接操作 Redis（通过 Orchestrator）
"""
from app.db.enums import JobStatus
from app.db.repositories.job_repo import JobRepository
from app.db.repositories.job_file_repo import JobFileRepository
from app.workers.pipeline import start_pipeline


# 合法的状态迁移图（参考 architecture-v2.md § 6.1）
VALID_TRANSITIONS: dict[JobStatus, list[JobStatus]] = {
    JobStatus.CREATED:           [JobStatus.AUDIO_EXTRACTING, JobStatus.FAILED],
    JobStatus.AUDIO_EXTRACTING:  [JobStatus.ASR_PROCESSING,   JobStatus.FAILED],
    JobStatus.ASR_PROCESSING:    [JobStatus.ANALYZING,         JobStatus.FAILED],
    JobStatus.ANALYZING:         [JobStatus.SCRIPT_GENERATING, JobStatus.FAILED],
    JobStatus.SCRIPT_GENERATING: [JobStatus.RENDERING,         JobStatus.FAILED],
    JobStatus.RENDERING:         [JobStatus.SUCCEEDED,         JobStatus.FAILED],
    JobStatus.SUCCEEDED:         [],
    JobStatus.FAILED:            [],
}


class JobService:
    """
    领域层：Job 聚合根服务

    TODO：
      - 实现 create_job：存库 + 触发 pipeline
      - 实现 validate_transition：防止非法跳转
    """

    def __init__(self, job_repo: JobRepository, job_file_repo: JobFileRepository):
        self.job_repo = job_repo
        self.job_file_repo = job_file_repo

    async def create_job(
        self,
        original_filename: str,
        video_storage_key: str,
        target_duration_seconds: int = 30,
        ad_tone: str | None = None,
    ) -> str:
        """
        创建 Job 聚合（jobs + job_files + Celery pipeline）。
        返回 job_id。

        TODO:
          1. INSERT jobs，status=CREATED
          2. INSERT job_files，file_type=SOURCE_VIDEO
          3. 调用 start_pipeline(job_id)
          4. 返回 job_id
        """
        raise NotImplementedError

    @staticmethod
    def validate_transition(current: JobStatus, target: JobStatus) -> None:
        """
        校验状态迁移合法性，非法迁移抛 ValueError。
        """
        allowed = VALID_TRANSITIONS.get(current, [])
        if target not in allowed:
            raise ValueError(
                f"非法状态迁移：{current.value} → {target.value}，"
                f"允许的目标状态：{[s.value for s in allowed]}"
            )
