"""
全局配置
通过 pydantic-settings 从环境变量或 .env 文件读取。
"""
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── 数据库 ──────────────────────────────────────────────────
    database_url: str = Field(default="postgresql+asyncpg://jucut:jucut@localhost:5432/jucut", alias="DATABASE_URL")

    # ── Redis ───────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── Celery ──────────────────────────────────────────────────
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # ── 阿里云 OSS ────────────────────────────────────────────────
    oss_endpoint: str = Field(default="https://oss-cn-beijing.aliyuncs.com", alias="OSS_ENDPOINT")
    oss_bucket: str = Field(default="jucut-storage", alias="OSS_BUCKET")
    oss_access_key_id: str = Field(default="", alias="OSS_ACCESS_KEY_ID")
    oss_access_key_secret: str = Field(default="", alias="OSS_ACCESS_KEY_SECRET")
    oss_key_prefix: str = Field(default="jucut", alias="OSS_KEY_PREFIX")

    # ── ASR（360 智脑 / volcengine）────────────────────────────
    asr_api_base_url: str = "https://api.360.cn"
    asr_api_key: str = ""
    asr_model: str = "volcengine/asr-turbo"

    # ── LLM（OpenAI 兼容接口）──────────────────────────────────
    llm_api_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
        "populate_by_name": True,
        "case_sensitive": False,
    }


settings = Settings()
