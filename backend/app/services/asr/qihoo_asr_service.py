"""
Layer6 基础设施层 - 360 智脑 ASR 服务实现
接口：POST https://api.360.cn/v1/audios/generations
模型：volcengine/asr-turbo

参考：docs/api.md 中的请求/响应格式
"""
from app.services.asr.asr_interface import ASRInterface
from app.config import settings


class QihooASRService(ASRInterface):
    """
    360 智脑 volcengine/asr-turbo 调用封装。

    TODO:
      - 实现 transcribe：上传音频 URL，调用 API，解析 extra_data
      - 处理 10943 / 429 等错误码
      - 提取 utterances（语级）和 words（词级）时间戳
    """

    def __init__(self):
        self.base_url = settings.asr_api_base_url
        self.api_key = settings.asr_api_key
        self.model = settings.asr_model

    async def transcribe(self, audio_path: str) -> dict:
        """
        返回：解析后的 ASR 结果字典（utterances 列表）
        格式参考 docs/api.md 中的成功返回样例

        TODO:
          1. 上传音频到可访问 URL（或本地 base64）
          2. POST /v1/audios/generations
          3. 解析 data.extra_data JSON
          4. 返回 result.utterances
        """
        raise NotImplementedError
