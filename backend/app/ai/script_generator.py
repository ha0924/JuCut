"""
Layer5 AI 层 - ScriptGenerator
职责：
  - 基于 SceneClip 列表和用户偏好构造编排 Prompt
  - 调用 LLM 生成符合 EditScript Schema 的剪辑脚本
  - 强 Pydantic 校验后返回（禁止不合格 JSON 入库）
"""
from typing import Optional

from app.ai.llm_client import LLMClient


class ScriptGenerator:
    """
    生成可被 MoviePy 直接消费的 EditScript JSON。

    TODO:
      - 实现 generate(scene_clips, ad_tone, target_duration) → EditScriptSchema
    """

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def generate(
        self,
        scene_clips: list[dict],
        ad_tone: Optional[str],
        target_duration_seconds: int,
    ) -> dict:
        """
        返回：EditScript 字典（通过 Pydantic EditScript Schema 校验）

        TODO:
          1. 按 ad_value_score 排序选取高价值片段
          2. 构造 Prompt（含时长约束、风格约束）
          3. 调用 llm.chat_completion（json_mode）
          4. Pydantic EditScript 强校验
          5. 返回 validated dict
        """
        raise NotImplementedError
