import logging
from pathlib import Path

import ffmpeg

logger = logging.getLogger(__name__)


class FFmpegService:
    """FFmpeg 音频提取服务（步骤①：视频 → 音频）。"""

    def __init__(self, ffmpeg_bin: str = "ffmpeg"):
        self.ffmpeg_bin = ffmpeg_bin

    async def extract_audio(
        self,
        video_path: str,
        output_path: str,
        sample_rate: int = 16000,
        channels: int = 1,
    ) -> str:
        """从视频中提取单声道 16kHz WAV 音频（Whisper 最优格式）。

        Args:
            video_path: 源视频路径
            output_path: 输出音频路径（.wav）
            sample_rate: 采样率，默认 16000
            channels: 声道数，默认 1（单声道）

        Returns:
            输出音频路径
        """
        import asyncio

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        logger.info("Extracting audio from %s → %s", video_path, output_path)

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            self._extract_sync,
            video_path,
            output_path,
            sample_rate,
            channels,
        )
        return output_path

    def _extract_sync(
        self,
        video_path: str,
        output_path: str,
        sample_rate: int,
        channels: int,
    ) -> None:
        (
            ffmpeg.input(video_path)
            .audio.output(
                output_path,
                ar=sample_rate,
                ac=channels,
                format="wav",
                loglevel="error",
            )
            .overwrite_output()
            .run(cmd=self.ffmpeg_bin)
        )
        logger.info("Audio extraction completed: %s", output_path)
