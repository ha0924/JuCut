from pydantic import BaseModel


class SceneClipOut(BaseModel):
    index: int
    start_ms: int
    end_ms: int
    emotion: str
    description: str
    clip_url: str


class SubtitleOut(BaseModel):
    start_ms: int
    end_ms: int
    text: str


class JobResultOut(BaseModel):
    job_id: str
    script: str
    final_video_url: str
    scenes: list[SceneClipOut]
    subtitles: list[SubtitleOut]
