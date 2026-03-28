import logging
from pathlib import Path

import aiofiles

from services.asr.asr_interface import SubtitleTimeline

logger = logging.getLogger(__name__)


class SubtitleService:
    """字幕服务：SRT 导出、时间线转文本等工具方法。"""

    async def export_srt(self, timeline: SubtitleTimeline, output_path: str) -> str:
        """将 SubtitleTimeline 导出为 SRT 文件。

        Args:
            timeline: 字幕时间线
            output_path: 输出 SRT 文件路径

        Returns:
            输出文件路径
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        srt_content = self._build_srt(timeline)

        async with aiofiles.open(output_path, "w", encoding="utf-8") as f:
            await f.write(srt_content)

        logger.info("SRT exported: %s (%d lines)", output_path, len(timeline.segments))
        return output_path

    def _build_srt(self, timeline: SubtitleTimeline) -> str:
        """将时间线转为 SRT 格式文本。"""
        lines = []
        for i, seg in enumerate(timeline.segments, start=1):
            start = _ms_to_srt_time(seg.start_ms)
            end = _ms_to_srt_time(seg.end_ms)
            lines.append(f"{i}\n{start} --> {end}\n{seg.text}\n")
        return "\n".join(lines)

    def timeline_to_text(self, timeline: SubtitleTimeline) -> str:
        """将时间线转为 LLM 可读的纯文本（含时间戳）。

        格式示例：
            [00:01:15,200 --> 00:01:16,000] 你以为你真的能赢我吗？
        """
        lines = []
        for seg in timeline.segments:
            start = _ms_to_srt_time(seg.start_ms)
            end = _ms_to_srt_time(seg.end_ms)
            lines.append(f"[{start} --> {end}] {seg.text}")
        return "\n".join(lines)


def _ms_to_srt_time(ms: int) -> str:
    """毫秒 → SRT 时间格式 HH:MM:SS,mmm。"""
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
