"""
Layer5 AI 层 - LLM 基础客户端
职责：封装 OpenAI 兼容接口调用（含 Token 统计、错误处理）
"""
from app.config import settings


class LLMClient:
    """
    OpenAI 兼容接口统一封装。
    支持：同步调用、流式调用、结构化输出解析

    TODO:
      - 实现 chat_completion(messages, response_format)
      - 实现 stream_completion(messages)
      - 统一记录 prompt_tokens / completion_tokens / latency_ms
    """

    def __init__(self):
        self.base_url = settings.llm_api_base_url
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model

    async def chat_completion(
        self,
        messages: list[dict],
        response_format: dict | None = None,
        temperature: float = 0.7,
    ) -> tuple[str, dict]:
        """
        发起 Chat Completion 请求。
        返回：(content_str, usage_dict)
        usage_dict 包含 {prompt_tokens, completion_tokens, latency_ms}

        TODO: 实现真实 API 调用
        """
        raise NotImplementedError
