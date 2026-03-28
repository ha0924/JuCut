from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 服务配置
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    debug: bool = False

    # 数据库
    database_url: str = "postgresql+asyncpg://drama:drama123@localhost:5432/drama_agent"

    # 存储
    storage_base_dir: str = "./storage"

    # LLM 配置
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o"
    openai_api_key: str = ""

    # ASR 配置
    whisper_model: str = "whisper-1"
    whisper_language: str = "zh"

    # FFmpeg
    ffmpeg_bin: str = "ffmpeg"

    # 固定租户 ID（MVP 单租户）
    default_tenant_id: str = "00000000-0000-0000-0000-000000000001"


settings = Settings()
