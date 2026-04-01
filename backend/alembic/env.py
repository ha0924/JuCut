"""
Alembic env.py — 使用同步方式运行迁移（asyncpg URL 转换为 psycopg2）。
"""
import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# 确保 backend 目录在 sys.path 中，以便导入 app 模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.base import Base          # noqa: E402
from app.db.models import *           # noqa: E402,F401,F403  — 触发所有 Model 注册

config = context.config

# 从 alembic.ini 读取日志配置
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_sync_url() -> str:
    """
    将 asyncpg URL 转换为 psycopg2 同步 URL，以便 Alembic 能正常连接。
    例如：postgresql+asyncpg://... → postgresql://...
    """
    url = config.get_main_option("sqlalchemy.url", "")
    return url.replace("+asyncpg", "")


def run_migrations_offline() -> None:
    """以 'offline' 模式运行迁移（仅生成 SQL，不连接数据库）。"""
    context.configure(
        url=_get_sync_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """以 'online' 模式运行迁移（连接数据库并执行）。"""
    cfg = config.get_section(config.config_ini_section) or {}
    cfg["sqlalchemy.url"] = _get_sync_url()

    connectable = engine_from_config(
        cfg,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
