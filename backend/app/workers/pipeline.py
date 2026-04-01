"""
Layer2 Worker 层 - Pipeline 入口
职责：组装 Celery chain，由 API 层调用触发完整处理流水线
"""
from celery import chain

from app.workers.tasks.audio import extract_audio
from app.workers.tasks.asr import run_asr
from app.workers.tasks.analyze import analyze_scenes
from app.workers.tasks.script import generate_script
from app.workers.tasks.render import render_video


def start_pipeline(job_id: str) -> str:
    """
    提交完整的处理 pipeline 到 Celery。
    返回 Celery task group ID，可用于后续跟踪。

    链式顺序（对应架构文档 § 10）：
      extract_audio → run_asr → analyze_scenes → generate_script → render_video
    """
    pipeline = chain(
        extract_audio.s(job_id),
        run_asr.s(),
        analyze_scenes.s(),
        generate_script.s(),
        render_video.s(),
    )
    result = pipeline.apply_async()
    return result.id
