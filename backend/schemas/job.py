from datetime import datetime
from pydantic import BaseModel, ConfigDict


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    status: str
    progress_pct: int
    failure_reason: str | None = None
    created_at: datetime
    updated_at: datetime

    # 将枚举转为字符串
    def model_post_init(self, __context) -> None:
        if hasattr(self.status, 'value'):
            object.__setattr__(self, 'status', self.status.value)


class JobListOut(BaseModel):
    jobs: list[JobOut]
    total: int
    limit: int
    offset: int


class JobCreateRequest(BaseModel):
    target_duration: int = 30
    ad_tone: str = "emotional"
