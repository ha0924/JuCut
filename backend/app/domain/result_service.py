"""
Layer4 领域层 - ResultService
职责：
  - 聚合 SUCCEEDED Job 的全量结果（视频 URL、脚本、字幕等）
  - 提供结果格式化与校验
"""


class ResultService:
    """
    组装 Job 完成后的结构化结果，供 /result 接口返回。

    TODO:
      - 联合查询 job_files + ad_scripts + subtitles
      - 组装成统一的 Result DTO
    """

    def __init__(self, db_session):
        self.db = db_session

    async def get_result(self, job_id: str) -> dict:
        """
        返回：
          {
            "job_id": str,
            "output_video_url": str,
            "edit_script": EditScript,
            "subtitles": [...],
          }

        TODO: 实现聚合查询
        """
        raise NotImplementedError
