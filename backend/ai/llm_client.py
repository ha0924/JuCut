import logging
from typing import Any

import litellm

from config import settings

logger = logging.getLogger(__name__)


async def chat(
    messages: list[dict],
    temperature: float = 0.3,
    max_tokens: int | None = None,
    return_usage: bool = False,
) -> str | tuple[str, dict]:
    """统一 LLM 调用入口（基于 LiteLLM）。

    Args:
        messages: OpenAI 格式消息列表
        temperature: 采样温度
        max_tokens: 最大输出 token 数（None 表示不限制）
        return_usage: 若为 True，返回 (content, usage_dict)

    Returns:
        LLM 输出文本，或 (文本, 用量字典) 二元组
    """
    model = f"{settings.llm_provider}/{settings.llm_model}"
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "api_key": settings.openai_api_key,
    }
    if max_tokens:
        kwargs["max_tokens"] = max_tokens

    logger.debug("LLM request: model=%s, messages=%d", model, len(messages))

    response = await litellm.acompletion(**kwargs)
    content = response.choices[0].message.content or ""

    if return_usage:
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
        }
        return content, usage

    return content
