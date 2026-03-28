class AppError(Exception):
    """项目异常基类。"""
    pass


class JobNotFoundError(AppError):
    def __init__(self, job_id: str):
        super().__init__(f"Job not found: {job_id}")
        self.job_id = job_id


class InvalidStatusTransitionError(AppError):
    def __init__(self, from_status: str, to_status: str):
        super().__init__(f"Invalid status transition: {from_status} → {to_status}")
        self.from_status = from_status
        self.to_status = to_status


class LLMParseError(AppError):
    """LLM 返回内容无法解析为预期格式。"""
    pass


class AsrError(AppError):
    """ASR 服务调用失败。"""
    pass


class RenderError(AppError):
    """视频渲染失败。"""
    pass


class StorageError(AppError):
    """文件存储操作失败。"""
    pass
