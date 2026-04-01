"""
Layer6 基础设施层 - Redis 客户端封装
职责：
  - 提供异步 Redis 连接池
  - 封装快照读写（job:snapshot:{job_id}）
  - 封装 Pub/Sub 事件发布
  - 封装分布式锁（job:lock:{job_id}）

Key Pattern（参考 architecture-v2.md § 11）：
  job:snapshot:{job_id}  → Hash, TTL 24h
  job:events:{job_id}    → Pub/Sub Channel
  job:lock:{job_id}      → String, TTL 60s
"""
import json
from typing import Optional

import redis.asyncio as aioredis

from app.config import settings


class RedisClient:
    """
    封装 JuCut 业务所需的 Redis 操作。
    底层使用 redis.asyncio（redis==5.0.4 内置）。

    连接池使用类变量懒初始化——整个进程共享同一个 ConnectionPool，
    首次调用 _get_conn() 时创建，后续复用。
    """

    SNAPSHOT_TTL = 86400   # 24h
    LOCK_TTL = 60          # 60s

    # 类变量：进程级共享连接池（单例）
    _pool: Optional[aioredis.Redis] = None

    # ── Key 生成 ──────────────────────────────────────────────────

    def snapshot_key(self, job_id: str) -> str:
        return f"job:snapshot:{job_id}"

    def events_channel(self, job_id: str) -> str:
        return f"job:events:{job_id}"

    def lock_key(self, job_id: str) -> str:
        return f"job:lock:{job_id}"

    # ── 连接池 ────────────────────────────────────────────────────

    def _get_conn(self) -> aioredis.Redis:
        """
        懒初始化：首次调用时创建 ConnectionPool，后续返回已有连接。
        decode_responses=True 保证 Hash value 均为 str，无需手动 decode。
        """
        if RedisClient._pool is None:
            RedisClient._pool = aioredis.from_url(
                settings.redis_url,
                decode_responses=True,
                encoding="utf-8",
            )
        return RedisClient._pool

    # ── 快照读写 ──────────────────────────────────────────────────

    async def get_snapshot(self, job_id: str) -> Optional[dict]:
        """HGETALL job:snapshot:{job_id}，Key 不存在（空 dict）时返回 None。"""
        conn = self._get_conn()
        data = await conn.hgetall(self.snapshot_key(job_id))
        return data if data else None

    async def set_snapshot(self, job_id: str, data: dict) -> None:
        """HSET mapping + EXPIRE 86400（24h）。"""
        conn = self._get_conn()
        key = self.snapshot_key(job_id)
        await conn.hset(key, mapping=data)
        await conn.expire(key, self.SNAPSHOT_TTL)

    # ── Pub/Sub ───────────────────────────────────────────────────

    async def publish_event(self, job_id: str, event: dict) -> None:
        """PUBLISH job:events:{job_id} json.dumps(event)。"""
        conn = self._get_conn()
        payload = json.dumps(event, ensure_ascii=False)
        await conn.publish(self.events_channel(job_id), payload)

    # ── 分布式锁 ──────────────────────────────────────────────────

    async def acquire_lock(self, job_id: str) -> bool:
        """
        SET job:lock:{job_id} "1" NX EX 60。
        成功获取锁返回 True，锁已被占用返回 False。
        """
        conn = self._get_conn()
        result = await conn.set(self.lock_key(job_id), "1", nx=True, ex=self.LOCK_TTL)
        return result is not None

    async def release_lock(self, job_id: str) -> None:
        """DEL job:lock:{job_id}。"""
        conn = self._get_conn()
        await conn.delete(self.lock_key(job_id))
