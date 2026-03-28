import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routers import jobs, files
from db.base import init_db
from utils.exceptions import (
    AppError,
    JobNotFoundError,
    InvalidStatusTransitionError,
)
from utils.logger import setup_logging

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理：启动时初始化 DB 连接池，关闭时清理。"""
    logger.info("Application startup: initializing database connection pool")
    await init_db()
    yield
    logger.info("Application shutdown: cleaning up resources")


app = FastAPI(
    title="短剧广告剪辑 Agent API",
    description="输入短剧视频，自动输出广告成片",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS 配置（开发环境允许所有来源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(jobs.router)
app.include_router(files.router)


# ── 全局异常处理器 ────────────────────────────────────────────────


@app.exception_handler(JobNotFoundError)
async def job_not_found_handler(request: Request, exc: JobNotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(InvalidStatusTransitionError)
async def invalid_transition_handler(request: Request, exc: InvalidStatusTransitionError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ── 健康检查 ──────────────────────────────────────────────────────


@app.get("/health", tags=["system"])
async def health_check():
    return {"status": "ok", "service": "drama-agent"}
