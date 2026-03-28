from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """所有 ORM Model 继承的统一 Base。"""
    pass


async def init_db() -> None:
    """应用启动时测试数据库连接（不自动建表，由 Alembic 迁移管理）。"""
    async with engine.begin() as conn:
        # 简单 ping 测试连接
        await conn.run_sync(lambda c: c.execute(__import__("sqlalchemy").text("SELECT 1")))
