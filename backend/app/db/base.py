"""
Layer7 数据层 - SQLAlchemy 异步引擎与 Session 工厂
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,          # 生产关闭 SQL 日志
    pool_pre_ping=True,  # 连接健康检查
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """所有 ORM Model 的公共基类"""
    pass
