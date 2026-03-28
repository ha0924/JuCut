import json
import logging
import re
import time

from pydantic import BaseModel, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from ai.llm_client import chat
from db.enums import LlmCallPurpose, LlmCallStatus
from db.repositories.llm_log_repo import LlmLogRepository

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
你是一位专业的短剧剪辑顾问。
根据提供的字幕文件，识别最具情感冲击力的场景片段，适合制作广告切片。

输出要求：
- 以 JSON 数组返回
- 每个元素包含如下字段：
  - clip_index: 场景序号（从0开始的整数）
  - start_ms: 起始时间（毫秒整数）
  - end_ms: 结束时间（毫秒整数）
  - emotion: 情感标签（SUSPENSE/ROMANCE/CONFLICT/COMEDY/DRAMATIC/EMOTIONAL/ACTION/NEUTRAL/OTHER）
  - tension_score: 张力评分 0.0-1.0
  - ad_value_score: 广告价值评分 0.0-1.0
  - scene_title: 场景标题（简短，10字以内）
  - scene_summary: 场景摘要（50字以内）
  - key_quote: 最具代表性台词
  - characters: 出现角色列表（字符串数组）
  - is_ad_candidate: 是否推荐为广告素材（布尔值）
- 不要输出任何其他文字，只输出合法 JSON 数组
""".strip()


class SceneClipData(BaseModel):
    clip_index: int
    start_ms: int
    end_ms: int
    emotion: str = "NEUTRAL"
    tension_score: float = 0.5
    ad_value_score: float = 0.5
    scene_title: str = ""
    scene_summary: str = ""
    key_quote: str = ""
    characters: list[str] = []
    is_ad_candidate: bool = False

    @field_validator("emotion")
    @classmethod
    def validate_emotion(cls, v: str) -> str:
        valid = {
            "SUSPENSE", "ROMANCE", "CONFLICT", "COMEDY",
            "DRAMATIC", "EMOTIONAL", "ACTION", "NEUTRAL", "OTHER",
        }
        return v.upper() if v.upper() in valid else "NEUTRAL"


class VideoAnalyzer:
    """LLM 驱动的视频场景分析器，输入字幕文本，输出结构化场景列表。"""

    async def analyze(
        self,
        job_id: str,
        subtitle_text: str,
        db: AsyncSession,
    ) -> list[SceneClipData]:
        """分析字幕，识别场景，入库并返回结构化结果。"""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"字幕内容：\n{subtitle_text}"},
        ]

        start_ts = time.monotonic()
        raw, usage = await chat(messages, temperature=0.3, return_usage=True)
        latency_ms = int((time.monotonic() - start_ts) * 1000)

        # 写入 LLM 调用日志
        await self._log_call(db, job_id, raw, usage, latency_ms)

        # 解析 LLM 输出
        scenes = self._parse(raw)

        # 场景入库
        await self._save_scenes(db, job_id, scenes, raw)

        return scenes

    def _parse(self, raw: str) -> list[SceneClipData]:
        """解析 LLM 返回的 JSON，带降级处理。"""
        cleaned = re.sub(r"```(?:json)?\n?", "", raw).strip()
        try:
            data = json.loads(cleaned)
            return [SceneClipData.model_validate(item) for item in data]
        except Exception as e:
            logger.warning("LLM output parse failed: %s | raw: %.300s", e, cleaned)
            return []

    async def _save_scenes(
        self,
        db: AsyncSession,
        job_id: str,
        scenes: list[SceneClipData],
        llm_raw: str,
    ) -> None:
        from db.repositories.scene_clip_repo import SceneClipRepository
        from db.enums import SceneEmotion

        repo = SceneClipRepository(db)
        records = []
        for s in scenes:
            try:
                emotion = SceneEmotion(s.emotion.upper())
            except ValueError:
                emotion = SceneEmotion.NEUTRAL

            records.append(
                {
                    "job_id": job_id,
                    "clip_index": s.clip_index,
                    "start_ms": s.start_ms,
                    "end_ms": s.end_ms,
                    "emotion": emotion,
                    "tension_score": s.tension_score,
                    "ad_value_score": s.ad_value_score,
                    "scene_title": s.scene_title,
                    "scene_summary": s.scene_summary,
                    "key_quote": s.key_quote,
                    "characters": s.characters,
                    "is_ad_candidate": s.is_ad_candidate,
                    "llm_raw_output": {"raw": llm_raw[:2000]},
                }
            )
        await repo.bulk_create(records)

    async def _log_call(
        self,
        db: AsyncSession,
        job_id: str,
        raw: str,
        usage: dict,
        latency_ms: int,
    ) -> None:
        from config import settings

        repo = LlmLogRepository(db)
        await repo.create(
            job_id=job_id,
            provider=settings.llm_provider,
            model_name=settings.llm_model,
            call_purpose=LlmCallPurpose.SCENE_ANALYSIS,
            status=LlmCallStatus.SUCCESS,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            cost_usd=0.0,  # 后续按模型价格计算
            latency_ms=latency_ms,
            response_summary=raw[:500],
        )
