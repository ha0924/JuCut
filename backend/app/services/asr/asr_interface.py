"""
Layer6 基础设施层 - ASR 服务接口（抽象基类）
便于后续替换不同 ASR 提供商
"""
from abc import ABC, abstractmethod


class ASRInterface(ABC):
    """ASR 服务抽象接口"""

    @abstractmethod
    async def transcribe(self, audio_path: str) -> dict:
        """
        转写音频文件。
        返回：原始 ASR JSON（包含 utterances + words 时间戳）
        """
        ...
