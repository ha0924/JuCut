import logging
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from config import settings
from utils.exceptions import AppError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("/{job_id}/{filename}")
async def get_file(job_id: str, filename: str):
    """下载/预览任务相关文件（视频、音频、字幕等）。"""
    # 路径安全检查：防止路径穿越
    safe_filename = Path(filename).name
    file_path = Path(settings.storage_base_dir) / job_id / safe_filename

    if not file_path.exists() or not file_path.is_file():
        raise AppError(f"文件不存在: {job_id}/{safe_filename}")

    # 根据扩展名推断 MIME 类型
    suffix = file_path.suffix.lower()
    media_type_map = {
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".avi": "video/x-msvideo",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".srt": "text/plain; charset=utf-8",
        ".vtt": "text/vtt",
        ".json": "application/json",
    }
    media_type = media_type_map.get(suffix, "application/octet-stream")

    return FileResponse(path=str(file_path), media_type=media_type)
