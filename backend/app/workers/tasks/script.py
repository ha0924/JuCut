"""
Layer2 Worker 层 - Task: generate_script
队列：llm_queue
职责：
  - 基于 scene_clips 分析结果生成 EditScript JSON
  - Pydantic 强校验后写 ad_scripts 表
  - 写 llm_call_logs

统一执行模板：
  1. 更新 DB 状态 → SCRIPT_GENERATING, progress_pct=70
  2. 更新 Redis 快照 & Pub/Sub 事件
  3. 查询 scene_clips，构造 Prompt
  4. 调用 LLM，Pydantic 校验输出
  5. 写 ad_scripts（is_active=True）+ llm_call_logs
"""
from celery import Task
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    max_retries=3,
    name="app.workers.tasks.script.generate_script",
    queue="llm_queue",
)
def generate_script(self: Task, context: dict) -> dict:
    """
    阶段 4：LLM 剪辑脚本生成
    入参：上游 analyze_scenes 返回的 context dict
    返回：{"job_id": str, "ad_script_id": str}

    TODO:
      1. 查询 scene_clips（按 ad_value_score DESC 取 Top N）
      2. 调用 ai.script_generator.generate
      3. Pydantic EditScript 强校验
      4. 写 ad_scripts（JSONB）+ llm_call_logs
    """
    try:
        raise NotImplementedError(f"[generate_script] context={context} 待实现")
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
