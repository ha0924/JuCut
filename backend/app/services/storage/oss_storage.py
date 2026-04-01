"""
Layer6 基础设施层 - OSSStorage
职责：阿里云 OSS 文件存取（替代 LocalStorage）
  - 上传 bytes 或本地文件到 OSS
  - 生成带签名的临时访问 URL
  - Worker 支持大文件流式上传（save_file 避免全量内存加载）

storage_key 格式：{oss_key_prefix}/{job_id}/{file_type}/{filename}
例：jucut/3d91-xxxx/SOURCE_VIDEO/input.mp4
"""
import asyncio
from typing import Optional

import oss2

from app.config import settings


class OSSStorage:
    """
    阿里云 OSS 存储封装。
    使用类变量单例缓存 oss2.Bucket，整个进程共享一个连接。
    阻塞 IO 通过 asyncio.run_in_executor 在线程池执行，不阻塞事件循环。
    """

    # 类变量单例：所有实例共享
    _bucket: Optional[oss2.Bucket] = None

    # ─── 内部工具 ──────────────────────────────────────────────

    def _get_bucket(self) -> oss2.Bucket:
        """懒初始化 oss2.Bucket（线程安全：Python GIL 保护 class-level 赋值）"""
        if OSSStorage._bucket is None:
            auth = oss2.Auth(
                settings.oss_access_key_id,
                settings.oss_access_key_secret,
            )
            OSSStorage._bucket = oss2.Bucket(
                auth,
                settings.oss_endpoint,
                settings.oss_bucket,
            )
        return OSSStorage._bucket

    # ─── 公开 API ─────────────────────────────────────────────

    def storage_key(self, job_id: str, file_type: str, filename: str) -> str:
        """
        构造 OSS Object Key（不含 bucket）。
        格式：{oss_key_prefix}/{job_id}/{file_type}/{filename}
        """
        return f"{settings.oss_key_prefix}/{job_id}/{file_type}/{filename}"

    async def save(
        self,
        job_id: str,
        file_type: str,
        filename: str,
        data: bytes,
    ) -> str:
        """
        将 bytes 上传至 OSS。
        适用：小文件（如 API 接收的 UploadFile 内容）。
        返回：storage_key（OSS Object Key）
        """
        key = self.storage_key(job_id, file_type, filename)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            self._get_bucket().put_object,
            key,
            data,
        )
        return key

    async def save_file(
        self,
        job_id: str,
        file_type: str,
        filename: str,
        local_path: str,
    ) -> str:
        """
        将本地文件流式上传至 OSS（避免大文件全量读入内存）。
        适用：Worker 处理后的音频/视频文件。
        返回：storage_key（OSS Object Key）
        """
        key = self.storage_key(job_id, file_type, filename)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            self._get_bucket().put_object_from_file,
            key,
            local_path,
        )
        return key

    def get_presigned_url(self, storage_key: str, expires: int = 3600) -> str:
        """
        生成预签名 GET URL（默认有效期 1 小时）。
        返回：可公网访问的临时 URL，用于 302 重定向或传给 ASR/外部服务。
        """
        return self._get_bucket().sign_url("GET", storage_key, expires)
