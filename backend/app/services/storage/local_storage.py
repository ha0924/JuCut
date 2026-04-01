"""
Layer6 基础设施层 - LocalStorage
职责：本地磁盘文件存取（MVP 阶段），接口兼容后续扩展为 OSS
"""
import os
from pathlib import Path

from app.config import settings


class LocalStorage:
    """
    本地文件系统存储。
    storage_key 格式：{job_id}/{file_type}/{filename}

    TODO:
      - 实现 save(job_id, file_type, filename, content) → storage_key
      - 实现 get_path(storage_key) → absolute_path
      - 实现 get_url(storage_key) → access_url（本地直接 /api/files/... 路径）
    """

    base_path: Path = Path(settings.storage_base_path)

    def storage_key(self, job_id: str, file_type: str, filename: str) -> str:
        return f"{job_id}/{file_type}/{filename}"

    async def save(
        self, job_id: str, file_type: str, filename: str, data: bytes
    ) -> str:
        """保存文件，返回 storage_key，TODO: 实现"""
        raise NotImplementedError

    def get_path(self, storage_key: str) -> Path:
        """返回文件绝对路径，TODO: 实现"""
        raise NotImplementedError

    def get_url(self, job_id: str, filename: str) -> str:
        return f"/api/files/{job_id}/{filename}"
