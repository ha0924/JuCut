import logging

from sqlalchemy.ext.asyncio import AsyncSession

from db.enums import JobStatus
from domain.job_service import JobService
from services.media.ffmpeg_service import FFmpegService
from services.asr.whisper_asr_service import WhisperAsrService
from services.subtitle.subtitle_service import SubtitleService
from services.renderer.moviepy_renderer import MoviePyRenderer
from services.storage.local_storage import LocalStorage
from ai.video_analyzer import VideoAnalyzer
from ai.script_generator import ScriptGenerator
from config import settings

logger = logging.getLogger(__name__)


class JobOrchestrator:
    """异步流水线驱动器，按阶段推进状态机。

    只关心流程顺序，不包含业务细节。
    任何阶段抛异常均捕获并置任务为 FAILED。
    """

    def __init__(self):
        self.storage = LocalStorage(settings.storage_base_dir)
        self.ffmpeg = FFmpegService(settings.ffmpeg_bin)
        self.asr = WhisperAsrService(settings.openai_api_key, settings.whisper_model, settings.whisper_language)
        self.subtitle_svc = SubtitleService()
        self.analyzer = VideoAnalyzer()
        self.script_gen = ScriptGenerator()
        self.renderer = MoviePyRenderer()

    async def run(self, job_id: str, db: AsyncSession) -> None:
        """执行完整流水线。"""
        job_svc = JobService(db)

        try:
            # ── 阶段①：音频提取 ──────────────────────────────────
            await job_svc.advance(job_id, JobStatus.AUDIO_EXTRACTING)
            job = await job_svc.get_job(job_id)
            source_video_path = self.storage.job_file_path(job_id, job.original_filename)
            audio_path = self.storage.job_file_path(job_id, "audio.wav")

            await self.ffmpeg.extract_audio(source_video_path, audio_path)
            logger.info("Job %s audio extracted to %s", job_id, audio_path)

            # ── 阶段②：ASR 语音识别 + 字幕入库 ──────────────────
            await job_svc.advance(job_id, JobStatus.ASR_PROCESSING)
            timeline = await self.asr.transcribe(audio_path)

            # 导出 SRT 并保存到磁盘
            srt_path = self.storage.job_file_path(job_id, "subtitle.srt")
            await self.subtitle_svc.export_srt(timeline, srt_path)

            # 字幕批量入库
            from db.repositories.subtitle_repo import SubtitleRepository
            sub_repo = SubtitleRepository(db)
            await sub_repo.bulk_create(job_id, timeline.segments)
            logger.info("Job %s ASR done, %d segments saved", job_id, len(timeline.segments))

            # ── 阶段③前半：LLM 剧情分析 ──────────────────────────
            await job_svc.advance(job_id, JobStatus.ANALYZING)
            subtitle_text = self.subtitle_svc.timeline_to_text(timeline)
            scenes = await self.analyzer.analyze(job_id, subtitle_text, db)
            logger.info("Job %s analysis done, %d scenes identified", job_id, len(scenes))

            # ── 阶段③后半：LLM 脚本生成 ──────────────────────────
            await job_svc.advance(job_id, JobStatus.SCRIPT_GENERATING)
            edit_script = await self.script_gen.generate(
                job_id=job_id,
                scenes=scenes,
                source_video_path=source_video_path,
                target_duration=job.target_duration_seconds,
                ad_tone=job.ad_tone or "emotional",
                db=db,
            )
            # 脚本落盘备份
            import json
            script_json_path = self.storage.job_file_path(job_id, "edit_script.json")
            await self.storage.write_text(script_json_path, json.dumps(edit_script, ensure_ascii=False, indent=2))
            logger.info("Job %s script generated", job_id)

            # ── 阶段④：MoviePy 渲染 ───────────────────────────────
            await job_svc.advance(job_id, JobStatus.RENDERING)
            output_path = self.storage.job_file_path(job_id, "output.mp4")
            await self.renderer.render(source_video_path, edit_script, output_path)
            logger.info("Job %s rendering completed: %s", job_id, output_path)

            # ── 完成 ──────────────────────────────────────────────
            await job_svc.advance(job_id, JobStatus.SUCCEEDED)
            logger.info("Job %s SUCCEEDED", job_id)

        except Exception as e:
            step = _current_step(e)
            logger.exception("Job %s pipeline failed at step=%r", job_id, step)
            await job_svc.fail(job_id, error=str(e), step=step)


def _current_step(exc: Exception) -> str:
    """从异常中推断失败阶段（简单实现）。"""
    msg = str(type(exc).__module__)
    if "ffmpeg" in msg:
        return "AUDIO_EXTRACTING"
    if "asr" in msg or "whisper" in msg:
        return "ASR_PROCESSING"
    if "analyzer" in msg:
        return "ANALYZING"
    if "script" in msg:
        return "SCRIPT_GENERATING"
    if "renderer" in msg or "moviepy" in msg:
        return "RENDERING"
    return "UNKNOWN"
