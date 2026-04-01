"""
Layer2 Worker 层 - Task: run_asr
队列：asr_queue
职责：
  - 调用 360 智脑 / volcengine ASR 转写音频
  - 清洗时间轴（修复负时间戳、过滤空文本）
  - 批量入库 subtitles 表
  - 生成标准 SRT 文件

统一执行模板：
  1. 更新 DB 状态 → ASR_PROCESSING, progress_pct=30
  2. 更新 Redis 快照 & Pub/Sub 事件
  3. 执行 ASR 调用
  4. 清洗并批量写 subtitles
  5. 生成 SRT，写 job_files.SUBTITLE_SRT
"""
from celery import Task
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    max_retries=3,
    name="app.workers.tasks.asr.run_asr",
    queue="asr_queue",
)
def run_asr(self: Task, context: dict) -> dict:
    """
    阶段 2：ASR 识别与清洗入库
    入参：上游 extract_audio 返回的 context dict
    返回：{"job_id": str, "subtitle_srt_path": str}

    TODO:
      1. 从 context 取 job_id, audio_path
      2. 调用 services.asr.qihoo_asr_service
      3. 调用 services.subtitle.subtitle_service 清洗入库
      4. 返回 context
    """
    try:
        raise NotImplementedError(f"[run_asr] context={context} 待实现")
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
