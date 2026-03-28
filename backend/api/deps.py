from db.base import async_session_factory
from sqlalchemy.ext.asyncio import AsyncSession
from typing import AsyncGenerator


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖注入：提供数据库 Session。每个请求独立 Session + 事务。"""
    async with async_session_factory() as session:
        async with session.begin():
            yield session
