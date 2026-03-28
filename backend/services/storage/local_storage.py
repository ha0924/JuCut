import logging
from pathlib import Path

import aiofiles

logger = logging.getLogger(__name__)


class LocalStorage:
    """本地文件系统存储服务。

    所有文件统一存放在 {base_dir}/{job_id}/ 目录下。
    """

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)

    def job_file_path(self, job_id: str, filename: str) -> str:
        """获取任务文件的绝对路径。

        Args:
            job_id: 任务 ID
            filename: 文件名（不含路径）

        Returns:
            绝对文件路径字符串
        """
        # 安全检查：只取文件名部分，防止路径穿越
        safe_name = Path(filename).name
        return str(self.base_dir / job_id / safe_name)

    def ensure_job_dir(self, job_id: str) -> Path:
        """确保任务目录存在，返回目录 Path 对象。"""
        job_dir = self.base_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        return job_dir

    async def write_bytes(self, file_path: str, content: bytes) -> None:
        """异步写入二进制文件。"""
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(file_path, "wb") as f:
            await f.write(content)
        logger.debug("Written %d bytes to %s", len(content), file_path)

    async def write_text(self, file_path: str, content: str, encoding: str = "utf-8") -> None:
        """异步写入文本文件。"""
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(file_path, "w", encoding=encoding) as f:
            await f.write(content)
        logger.debug("Written text file: %s", file_path)

    async def read_bytes(self, file_path: str) -> bytes:
        """异步读取二进制文件。"""
        async with aiofiles.open(file_path, "rb") as f:
            return await f.read()

    async def read_text(self, file_path: str, encoding: str = "utf-8") -> str:
        """异步读取文本文件。"""
        async with aiofiles.open(file_path, "r", encoding=encoding) as f:
            return await f.read()

    def exists(self, file_path: str) -> bool:
        return Path(file_path).exists()
