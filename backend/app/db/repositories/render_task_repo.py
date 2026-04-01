"""
Layer7 数据层 - RenderTaskRepository
"""
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.render_task import RenderTask


class RenderTaskRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, job_id: UUID) -> RenderTask:
        """INSERT render_tasks（初始 status=PENDING），返回 RenderTask"""
        render_task = RenderTask(job_id=job_id, status="PENDING", progress_pct=0)
        self.db.add(render_task)
        await self.db.flush()
        await self.db.refresh(render_task)
        return render_task

    async def update_progress(self, render_task_id: UUID, progress_pct: int) -> None:
        """UPDATE progress_pct"""
        await self.db.execute(
            update(RenderTask)
            .where(RenderTask.id == render_task_id)
            .values(
                progress_pct=progress_pct,
                updated_at=datetime.now(timezone.utc),
            )
        )

    async def mark_succeeded(self, render_task_id: UUID, output_file_id: UUID) -> None:
        """UPDATE status=SUCCEEDED, output_file_id, progress_pct=100"""
        await self.db.execute(
            update(RenderTask)
            .where(RenderTask.id == render_task_id)
            .values(
                status="SUCCEEDED",
                output_file_id=output_file_id,
                progress_pct=100,
                updated_at=datetime.now(timezone.utc),
            )
        )

    async def mark_failed(self, render_task_id: UUID, error_message: str) -> None:
        """UPDATE status=FAILED, error_message"""
        await self.db.execute(
            update(RenderTask)
            .where(RenderTask.id == render_task_id)
            .values(
                status="FAILED",
                error_message=error_message,
                updated_at=datetime.now(timezone.utc),
            )
        )
