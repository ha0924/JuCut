import re
from pathlib import Path


def sanitize_filename(filename: str) -> str:
    """去除文件名中的非法字符，防止路径穿越。"""
    # 只保留文件名部分（去掉目录）
    name = Path(filename).name
    # 替换非字母数字下划线点的字符
    safe = re.sub(r"[^\w\-_\. ]", "_", name)
    return safe.strip() or "unknown"


def ensure_dir(path: str) -> Path:
    """确保目录存在，不存在则创建。"""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
