"""
Layer6 基础设施层 - FFmpegService
职责：封装 FFmpeg 音频提取操作
  - 从视频文件中抽取 16kHz 单声道 WAV
  - 使用 ffmpeg-python 库，通过 run_in_executor 异步化
  - 超时：10 分钟
  - 失败时抛出 FFmpegError（自定义异常）
"""
import asyncio
import os

import ffmpeg


class FFmpegError(RuntimeError):
    """FFmpeg 执行失败时抛出"""

    def __init__(self, message: str, stderr: bytes = b""):
        super().__init__(message)
        self.stderr = stderr


class FFmpegService:
    """
    FFmpeg 操作封装。
    所有 CPU/IO 密集型操作在线程池中执行，不阻塞 asyncio 事件循环。
    """

    TIMEOUT_SECONDS = 600  # 10 分钟

    async def extract_audio(
        self,
        video_path: str,
        output_dir: str,
    ) -> str:
        """
        从视频提取 16kHz 单声道 WAV。

        等价命令：
            ffmpeg -i {video_path} -vn -ar 16000 -ac 1 -f wav {output_path}

        参数：
            video_path  — 本地视频文件绝对路径
            output_dir  — 输出目录（自动创建）

        返回：
            音频文件绝对路径（output_dir/{basename}_audio.wav）

        异常：
            FFmpegError  — FFmpeg 进程退出非零或超时
        """
        os.makedirs(output_dir, exist_ok=True)
        basename = os.path.splitext(os.path.basename(video_path))[0]
        output_path = os.path.join(output_dir, f"{basename}_audio.wav")

        # 构造 ffmpeg 流：去视频轨、16kHz、单声道、WAV 格式
        stream = (
            ffmpeg
            .input(video_path)
            .output(output_path, vn=None, ar=16000, ac=1, f="wav")
            .overwrite_output()
        )

        loop = asyncio.get_event_loop()
        try:
            # 通过 wait_for 控制超时；_run_stream 在线程池中执行同步调用
            await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    self._run_stream,
                    stream,
                ),
                timeout=self.TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            raise FFmpegError(
                f"FFmpeg 超时（>{self.TIMEOUT_SECONDS}s）：{video_path}"
            )
        except ffmpeg.Error as exc:
            stderr = exc.stderr if exc.stderr else b""
            raise FFmpegError(
                f"FFmpeg 执行失败：{exc}",
                stderr=stderr,
            ) from exc

        return output_path

    @staticmethod
    def _run_stream(stream) -> None:
        """在同步线程中执行 ffmpeg 流（供 run_in_executor 调用）"""
        stream.run(quiet=True)
