import json
import logging
import re
import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ai.llm_client import chat
from ai.video_analyzer import SceneClipData
from db.enums import LlmCallPurpose, LlmCallStatus
from db.repositories.llm_log_repo import LlmLogRepository

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
你是一位专业的短剧广告剪辑脚本创作者。
基于提供的场景分析结果，生成一份结构化的广告剪辑脚本 JSON。

要求：
1. 按 HOOK → CONFLICT/HIGHLIGHT → CTA 结构排列分镜
2. 优先选择 ad_value_score 高的场景
3. 控制总时长在目标时长范围内
4. 每个 clip 的 subtitles 使用场景的 key_quote

输出 EditScript JSON 格式，字段说明：
- meta: { job_id, ad_theme, moviepy_version }
- global: { output_path, resolution, fps, codec, bitrate, audio_codec, audio_bitrate, preset, pixel_format, threads }
- background_music: { src, volume, loop }
- clips: 分镜数组，每项包含 { clip_id, purpose, emotion, src, t_start_ms, t_end_ms, volume, effects, transition, subtitles }

只输出合法 JSON，不要有其他文字。
""".strip()


class ScriptGenerator:
    """LLM 驱动的广告脚本生成器。"""

    async def generate(
        self,
        job_id: str,
        scenes: list[SceneClipData],
        source_video_path: str,
        target_duration: int,
        ad_tone: str,
        db: AsyncSession,
    ) -> dict[str, Any]:
        """生成结构化剪辑脚本 JSON，入库并返回。"""
        scenes_json = json.dumps(
            [s.model_dump() for s in scenes],
            ensure_ascii=False,
            indent=2,
        )

        user_msg = (
            f"任务 ID: {job_id}\n"
            f"源视频路径: {source_video_path}\n"
            f"目标时长: {target_duration} 秒\n"
            f"广告风格: {ad_tone}\n\n"
            f"场景分析结果:\n{scenes_json}"
        )

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]

        start_ts = time.monotonic()
        raw, usage = await chat(messages, temperature=0.5, return_usage=True)
        latency_ms = int((time.monotonic() - start_ts) * 1000)

        # 写入调用日志
        await self._log_call(db, job_id, raw, usage, latency_ms)

        # 解析脚本
        edit_script = self._parse(raw)

        # 脚本入库
        await self._save_script(db, job_id, edit_script, raw)

        return edit_script

    def _parse(self, raw: str) -> dict[str, Any]:
        cleaned = re.sub(r"```(?:json)?\n?", "", raw).strip()
        try:
            return json.loads(cleaned)
        except Exception as e:
            logger.warning("Script parse failed: %s | raw: %.300s", e, cleaned)
            return {"clips": [], "global": {}, "meta": {}}

    async def _save_script(
        self,
        db: AsyncSession,
        job_id: str,
        script: dict,
        llm_raw: str,
    ) -> None:
        from db.repositories.ad_script_repo import AdScriptRepository
        from db.repositories.scene_clip_repo import SceneClipRepository

        repo = AdScriptRepository(db)
        clips = script.get("clips", [])
        meta = script.get("meta", {})

        await repo.create_with_segments(
            job_id=job_id,
            hook_text=_extract_hook_text(clips),
            cta_text=_extract_cta_text(clips),
            scene_count=len(clips),
            llm_raw_output=llm_raw[:5000],
            segments=[
                {
                    "segment_index": i,
                    "segment_type": c.get("purpose", "HIGHLIGHT"),
                    "source_start_ms": c.get("t_start_ms", 0),
                    "source_end_ms": c.get("t_end_ms", 0),
                    "subtitle_text": _clip_subtitle(c),
                }
                for i, c in enumerate(clips)
            ],
        )

    async def _log_call(self, db, job_id, raw, usage, latency_ms):
        from config import settings

        repo = LlmLogRepository(db)
        await repo.create(
            job_id=job_id,
            provider=settings.llm_provider,
            model_name=settings.llm_model,
            call_purpose=LlmCallPurpose.SCRIPT_GENERATION,
            status=LlmCallStatus.SUCCESS,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            cost_usd=0.0,
            latency_ms=latency_ms,
            response_summary=raw[:500],
        )


def _extract_hook_text(clips: list[dict]) -> str:
    for c in clips:
        if c.get("purpose") == "HOOK":
            subs = c.get("subtitles", [])
            return subs[0].get("text", "") if subs else ""
    return ""


def _extract_cta_text(clips: list[dict]) -> str:
    for c in reversed(clips):
        if c.get("purpose") == "CTA":
            subs = c.get("subtitles", [])
            return subs[0].get("text", "") if subs else ""
    return ""


def _clip_subtitle(clip: dict) -> str:
    subs = clip.get("subtitles", [])
    return " ".join(s.get("text", "") for s in subs)
