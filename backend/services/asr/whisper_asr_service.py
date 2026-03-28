import logging

from openai import AsyncOpenAI

from services.asr.asr_interface import IAsrService, SubtitleSegment, SubtitleTimeline

logger = logging.getLogger(__name__)


class WhisperAsrService(IAsrService):
    """调用 OpenAI Whisper API 进行语音识别（步骤②）。

    使用 verbose_json 格式获取 segment 级别时间戳。
    """

    def __init__(self, api_key: str, model: str = "whisper-1", language: str = "zh"):
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self._language = language

    async def transcribe(self, audio_path: str) -> SubtitleTimeline:
        """将音频文件上传至 Whisper API，获取带时间戳字幕。"""
        logger.info("Starting ASR transcription: %s", audio_path)

        with open(audio_path, "rb") as audio_file:
            response = await self._client.audio.transcriptions.create(
                model=self._model,
                file=audio_file,
                response_format="verbose_json",
                language=self._language,
                timestamp_granularities=["segment"],
            )

        timeline = self._to_timeline(response)
        logger.info(
            "ASR completed: %d segments, language=%s",
            len(timeline.segments),
            timeline.language,
        )
        return timeline

    def _to_timeline(self, response) -> SubtitleTimeline:
        """将 Whisper verbose_json 响应转为内部 SubtitleTimeline 格式。"""
        segments = []
        for seg in response.segments or []:
            segments.append(
                SubtitleSegment(
                    start_ms=int(seg.start * 1000),
                    end_ms=int(seg.end * 1000),
                    text=seg.text.strip(),
                )
            )
        return SubtitleTimeline(
            segments=segments,
            language=getattr(response, "language", "zh"),
            asr_provider="openai_whisper",
        )
