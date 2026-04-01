"""
Layer2 Worker 层 - Task: analyze_scenes
队列：llm_queue
职责：
  - 读取 subtitles 表，拼接 SRT 文本
  - 调用 LLM 进行剧情分析
  - 批量写 scene_clips 表
  - 写 llm_call_logs

统一执行模板：
  1. 更新 DB 状态 → ANALYZING, progress_pct=50
  2. 更新 Redis 快照 & Pub/Sub 事件
  3. 拼接 Prompt，调用 LLM
  4. Pydantic Schema 校验输出
  5. 批量写 scene_clips + llm_call_logs
"""
from celery import Task
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    max_retries=3,
    name="app.workers.tasks.analyze.analyze_scenes",
    queue="llm_queue",
)
def analyze_scenes(self: Task, context: dict) -> dict:
    """
    阶段 3：LLM 剧情分析
    入参：上游 run_asr 返回的 context dict
    返回：{"job_id": str}

    TODO:
      1. 查询 subtitles 表，拼接 SRT 文本
      2. 调用 ai.video_analyzer.analyze
      3. Pydantic 校验，批量写 scene_clips
      4. 写 llm_call_logs（token/cost）
    """
    try:
        raise NotImplementedError(f"[analyze_scenes] context={context} 待实现")
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
