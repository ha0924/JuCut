"""
Layer1 接入层 - FastAPI 依赖注入
提供：DB Session、Redis 连接等公共依赖
"""
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import AsyncSessionLocal
from app.services.redis_client import RedisClient


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    提供异步数据库 Session 的依赖注入。
    Usage:
        db: AsyncSession = Depends(get_db)
    """
    async with AsyncSessionLocal() as session:
        async with session.begin():
            yield session


# 模块级单例：RedisClient 使用类变量连接池，整个进程共享一个 pool
_redis_client = RedisClient()


async def get_redis() -> RedisClient:
    """
    提供 Redis 客户端的依赖注入。
    RedisClient 内部使用类变量连接池（单例），此处直接返回模块级实例。
    Usage:
        redis: RedisClient = Depends(get_redis)
    """
    return _redis_client
