from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str = Field(default="postgresql+asyncpg://postgres:postgres@localhost:5432/issue_tracker")
    TEST_DATABASE_URL: str = Field(default="postgresql+asyncpg://postgres:postgres@localhost:5432/issue_tracker_test")
    REDIS_URL: str = Field(default="redis://localhost:6379/0")
    SECRET_KEY: str = Field(default="94c8e7efd324b123687be6782ffbc12301928374ae123984712039abcdfef102")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ANTHROPIC_API_KEY: str = Field(default="mock-key-or-replace-with-real-anthropic-key")
    GEMINI_API_KEY: str = Field(default="mock-key-or-replace-with-real-gemini-key")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
