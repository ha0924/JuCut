"""
Layer7 数据层 - 枚举定义
与 PostgreSQL job_status ENUM 类型一一对应
"""
import enum


class JobStatus(str, enum.Enum):
    """任务状态枚举（参考 architecture-v2.md § 6.1）"""
    CREATED           = "CREATED"
    AUDIO_EXTRACTING  = "AUDIO_EXTRACTING"
    ASR_PROCESSING    = "ASR_PROCESSING"
    ANALYZING         = "ANALYZING"
    SCRIPT_GENERATING = "SCRIPT_GENERATING"
    RENDERING         = "RENDERING"
    SUCCEEDED         = "SUCCEEDED"
    FAILED            = "FAILED"


# 模块级常量（不污染枚举成员，避免被 SQLAlchemy ENUM 错误迭代）
JOB_STATUS_PROGRESS: dict[str, int] = {
    "CREATED":           0,
    "AUDIO_EXTRACTING":  10,
    "ASR_PROCESSING":    30,
    "ANALYZING":         50,
    "SCRIPT_GENERATING": 70,
    "RENDERING":         85,
    "SUCCEEDED":         100,
    "FAILED":            0,
}
