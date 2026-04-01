"""
Layer1 接入层 - FastAPI 应用入口
职责：HTTP 协议转换、参数校验、启动任务、SSE 输出、健康检查
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routers import jobs, files
from app.config import settings
from urllib3.exceptions import NotOpenSSLWarning
import warnings

warnings.filterwarnings("ignore", category=NotOpenSSLWarning)
app = FastAPI(
    title="JuCut API",
    description="短剧智能剪辑系统后端 API",
    version="2.0.0",
)

# CORS 配置（开发阶段全放开，生产按需收紧）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 路由注册
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
app.include_router(files.router, prefix="/api/files", tags=["files"])


@app.get("/health", tags=["health"])
async def health_check():
    """健康检查接口 — 探测 DB（SELECT 1）与 Redis（PING）连通性"""
    from app.db.base import engine
    from app.services.redis_client import RedisClient

    results: dict = {"status": "ok", "db": "unknown", "redis": "unknown"}

    # ── DB 探针 ────────────────────────────────────────────────────
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        results["db"] = "ok"
    except Exception as exc:
        results["db"] = f"error: {exc}"
        results["status"] = "degraded"

    # ── Redis 探针 ─────────────────────────────────────────────────
    try:
        rc = RedisClient()
        await rc._get_conn().ping()
        results["redis"] = "ok"
    except Exception as exc:
        results["redis"] = f"error: {exc}"
        results["status"] = "degraded"

    return results
