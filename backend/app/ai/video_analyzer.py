"""
Layer5 AI 层 - VideoAnalyzer
职责：
  - 构造剧情分析 Prompt
  - 调用 LLM
  - 解析并 Pydantic 校验返回的场景结构
  - 返回结构化 SceneClip 列表
"""
from app.ai.llm_client import LLMClient


class VideoAnalyzer:
    """
    基于 SRT 文本，调用 LLM 分析场景段落。

    TODO:
      - 实现 analyze(srt_text, job_id) → list[SceneClipSchema]
      - Pydantic Schema 强校验（所有 LLM 输出必须先经过 Schema 校验再入库）
    """

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def analyze(self, srt_text: str, job_id: str) -> list[dict]:
        """
        入参：SRT 格式字幕全文
        返回：符合 SceneClip Schema 的字典列表

        TODO:
          1. 构造系统 Prompt + 用户 Prompt（含 SRT）
          2. 调用 llm.chat_completion
          3. JSON 解析 + Pydantic 校验
          4. 返回 validated scene list
        """
        raise NotImplementedError
