"""
Layer6 基础设施层 - Renderer 接口（抽象基类）
"""
from abc import ABC, abstractmethod


class RendererInterface(ABC):

    @abstractmethod
    async def render(
        self,
        source_video_path: str,
        edit_script: dict,
        output_path: str,
        progress_callback=None,
    ) -> str:
        """
        执行剪辑渲染，返回输出视频路径。
        progress_callback(pct: int) 用于细粒度上报进度。
        """
        ...
