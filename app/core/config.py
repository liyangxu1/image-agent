from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "image-agent"
    API_V1_STR: str = "/api/v1"
    SUB2API_BASE_URL: str = ""
    SUB2API_API_KEY: SecretStr = SecretStr("")
    SUB2API_ANALYSIS_MODEL: str = "gpt-6.1-sol"
    SUB2API_IMAGE_MODEL: str = "gpt-image-2.5-sunburst"


settings = Settings()
