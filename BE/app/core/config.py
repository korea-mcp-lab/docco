from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    MYSQL_HOST: str
    MYSQL_PORT: int
    MYSQL_ROOT_PASSWORD: str
    MYSQL_DATABASE: str
    MYSQL_USER: str
    MYSQL_PASSWORD: str

    OPENAI_API_KEY: str | None = None
    OPENAI_API_BASE: str | None = None
    OPENAI_MODEL: str | None = "gpt-5"

    NOTION_API_KEY: str | None = None
    GITHUB_API_TOKEN: str | None = None
    SLACK_BOT_TOKEN: str | None = None
    DEFAULT_SUMMARY_CHANNEL: str | None = None
    DISCORD_WEBHOOK_URL: str | None = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

@lru_cache()
def get_setting() -> Settings:
    return Settings()