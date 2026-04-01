"""
Layer2 Worker 层 - Task: render_video
队列：render_queue
职责：
  - 读取 ad_scripts（is_active=True）的 EditScript JSON
  - 调用 MoviePy 渲染成片
  - 写 render_tasks + job_files.OUTPUT_VIDEO
  - 推进状态到 SUCCEEDED

统一执行模板：
  1. 更新 DB 状态 → RENDERING, progress_pct=85
  2. 更新 Redis 快照 & Pub/Sub 事件
  3. 执行 MoviePy 渲染（可细粒度上报进度）
  4. 写 render_tasks + job_files
  5. 推进状态 → SUCCEEDED，progress_pct=100
  6. 发布 done 事件
"""
from celery import Task
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    max_retries=3,
    name="app.workers.tasks.render.render_video",
    queue="render_queue",
)
def render_video(self: Task, context: dict) -> dict:
    """
    阶段 5：MoviePy 视频渲染
    入参：上游 generate_script 返回的 context dict
    返回：{"job_id": str, "output_video_url": str}

    TODO:
      1. 读取 ad_scripts.script_json（is_active=True）
      2. 调用 services.renderer.moviepy_renderer
      3. 写 render_tasks（RUNNING → SUCCEEDED）
      4. 写 job_files（OUTPUT_VIDEO）
      5. 推进 jobs.status → SUCCEEDED
      6. 发布 done 事件到 Redis Pub/Sub
    """
    try:
        raise NotImplementedError(f"[render_video] context={context} 待实现")
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
