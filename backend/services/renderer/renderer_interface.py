from abc import ABC, abstractmethod
from typing import Any


class IVideoRenderer(ABC):
    """视频渲染器抽象接口（MoviePy 2.x 实现，可替换为纯 FFmpeg 实现）。"""

    @abstractmethod
    async def render(
        self,
        source_video_path: str,
        edit_script: dict[str, Any],
        output_path: str,
    ) -> str:
        """根据 EditScript JSON 渲染视频。

        Args:
            source_video_path: 源视频路径
            edit_script: 符合 EditScript 格式的字典
            output_path: 输出视频路径

        Returns:
            输出视频文件路径
        """
        ...
