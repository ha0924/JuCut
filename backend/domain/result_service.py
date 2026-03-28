import logging

from sqlalchemy.ext.asyncio import AsyncSession

from db.models.job import Job
from db.models.ad_script import AdScript
from db.repositories.job_repo import JobRepository
from db.repositories.ad_script_repo import AdScriptRepository
from db.repositories.scene_clip_repo import SceneClipRepository
from db.repositories.subtitle_repo import SubtitleRepository
from db.enums import JobStatus
from schemas.result import JobResultOut, SceneClipOut, SubtitleOut
from utils.exceptions import AppError, JobNotFoundError

logger = logging.getLogger(__name__)


class ResultService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.job_repo = JobRepository(db)
        self.script_repo = AdScriptRepository(db)
        self.scene_repo = SceneClipRepository(db)
        self.subtitle_repo = SubtitleRepository(db)

    async def get_result(self, job_id: str) -> JobResultOut:
        """获取任务完整结果（仅 SUCCEEDED 可用）。"""
        job = await self.job_repo.get(job_id)
        if job is None:
            raise JobNotFoundError(job_id)

        if job.status != JobStatus.SUCCEEDED:
            raise AppError(
                f"任务尚未完成，当前状态: {job.status.value}（仅 SUCCEEDED 状态可获取结果）"
            )

        # 加载活跃脚本
        script = await self.script_repo.get_active(job_id)
        script_text = script.voiceover_text if script else ""

        # 加载场景片段
        scenes = await self.scene_repo.list_by_job(job_id)

        # 加载字幕（仅关键行）
        subtitles = await self.subtitle_repo.list_key_lines(job_id)

        # 成片 URL
        final_video_url = f"/api/files/{job_id}/output.mp4"

        return JobResultOut(
            job_id=job_id,
            script=script_text or "",
            final_video_url=final_video_url,
            scenes=[
                SceneClipOut(
                    index=sc.clip_index,
                    start_ms=sc.start_ms,
                    end_ms=sc.end_ms,
                    emotion=sc.emotion.value if sc.emotion else "NEUTRAL",
                    description=sc.scene_summary or "",
                    clip_url=f"/api/files/{job_id}/clip_{sc.clip_index:03d}.mp4",
                )
                for sc in scenes
            ],
            subtitles=[
                SubtitleOut(
                    start_ms=sub.start_ms,
                    end_ms=sub.end_ms,
                    text=sub.text_corrected or sub.text_original,
                )
                for sub in subtitles
            ],
        )
