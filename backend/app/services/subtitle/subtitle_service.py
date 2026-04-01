"""
Layer6 基础设施层 - SubtitleService
职责：
  - 清洗 ASR 原始输出（修复负时间戳、过滤空文本、合并重叠区间）
  - 批量写 subtitles 表
  - 生成标准 SRT 文件
"""


class SubtitleService:
    """
    ASR 结果清洗与字幕入库。

    TODO:
      - 实现 clean_utterances(utterances) → list[dict]
      - 实现 bulk_insert_subtitles(job_id, cleaned) → None
      - 实现 generate_srt(utterances, output_path) → str
    """

    async def clean_utterances(self, utterances: list[dict]) -> list[dict]:
        """
        清洗规则：
          - 过滤 start_time == -1 的词级条目
          - 修复 start_ms > end_ms 的异常区间
          - 过滤空文本段

        TODO: 实现清洗逻辑
        """
        raise NotImplementedError

    async def bulk_insert_subtitles(
        self, job_id: str, utterances: list[dict], db_session
    ) -> None:
        """批量插入 subtitles 表，TODO: 实现"""
        raise NotImplementedError

    def generate_srt(self, utterances: list[dict], output_path: str) -> str:
        """生成 SRT 格式文件，返回文件路径，TODO: 实现"""
        raise NotImplementedError
