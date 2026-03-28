from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class SubtitleSegment:
    start_ms: int
    end_ms: int
    text: str
    speaker: str | None = None
    confidence: float | None = None


@dataclass
class SubtitleTimeline:
    segments: list[SubtitleSegment] = field(default_factory=list)
    language: str = "zh"
    asr_provider: str = "openai_whisper"


class IAsrService(ABC):
    """ASR 服务抽象接口（可替换为 faster-whisper、云端 ASR 等）。"""

    @abstractmethod
    async def transcribe(self, audio_path: str) -> SubtitleTimeline:
        """将音频文件转写为带时间戳的字幕时间线。

        Args:
            audio_path: 音频文件路径

        Returns:
            SubtitleTimeline 对象
        """
        ...
