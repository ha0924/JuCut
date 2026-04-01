"""
Layer2 Worker 层 - Celery 应用初始化
职责：配置 Celery App、队列路由、Worker 并发策略
"""
from celery import Celery
from app.config import settings

celery_app = Celery(
    "jucut",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.workers.tasks.audio",
        "app.workers.tasks.asr",
        "app.workers.tasks.analyze",
        "app.workers.tasks.script",
        "app.workers.tasks.render",
    ],
)

# ── 队列路由配置（对应架构文档 § 10.2）─────────────────────────
celery_app.conf.task_routes = {
    "app.workers.tasks.audio.*":   {"queue": "audio_queue"},
    "app.workers.tasks.asr.*":     {"queue": "asr_queue"},
    "app.workers.tasks.analyze.*": {"queue": "llm_queue"},
    "app.workers.tasks.script.*":  {"queue": "llm_queue"},
    "app.workers.tasks.render.*":  {"queue": "render_queue"},
}

# ── 序列化 ────────────────────────────────────────────────────
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]

# ── 时区 ─────────────────────────────────────────────────────
celery_app.conf.timezone = "Asia/Shanghai"
celery_app.conf.enable_utc = True
