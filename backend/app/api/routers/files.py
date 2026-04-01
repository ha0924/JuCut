"""
Layer1 接入层 - Files 路由
职责：
  - GET /api/files/{job_id}/{filename}  文件访问（OSS 302 重定向）

OSS 模式：
  - 从 job_files 表按 job_id + filename 查找 storage_key
  - 生成预签名 URL（有效期 1 小时）
  - 返回 302 RedirectResponse，客户端直接访问 OSS
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.db.models.job_file import JobFile
from app.services.storage.oss_storage import OSSStorage

router = APIRouter()


@router.get("/{job_id}/{filename}")
async def get_file(
    job_id: UUID,
    filename: str,
    db: AsyncSession = Depends(get_db),
):
    """
    根据 job_id + filename 提供文件访问（OSS 302 重定向）。

    执行流程：
      1. 从 job_files 表按 job_id + storage_key 后缀匹配 filename
      2. OSSStorage.get_presigned_url(storage_key) → 预签名 URL（1小时有效）
      3. 返回 302 RedirectResponse，客户端直接向 OSS 拉取文件
    """
    # Step 1: 从 job_files 查找匹配的记录
    # storage_key 格式：{prefix}/{job_id}/{file_type}/{filename}
    # 用 LIKE 匹配结尾的 filename 部分
    result = await db.execute(
        select(JobFile).where(
            JobFile.job_id == job_id,
            JobFile.storage_key.like(f"%/{filename}"),
        )
    )
    job_file = result.scalar_one_or_none()

    if job_file is None:
        raise HTTPException(
            status_code=404,
            detail=f"文件 {filename} 在 job {job_id} 中不存在",
        )

    # Step 2: 生成预签名 URL
    oss = OSSStorage()
    presigned_url = oss.get_presigned_url(job_file.storage_key, expires=3600)

    # Step 3: 302 重定向到 OSS 预签名 URL
    return RedirectResponse(url=presigned_url, status_code=302)
