from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional
import os

ENV = os.getenv("ENV", "local").lower()
print(f"[CONFIG] ENV: {ENV}")

class Settings(BaseSettings):
    # MySQL
    MYSQL_HOST: str
    MYSQL_PORT: int
    MYSQL_DATABASE: str
    MYSQL_USER: str
    MYSQL_PASSWORD: str

    # Redis
    REDIS_HOST: str
    REDIS_PORT: int

    # Redis USER/PASSWORD는 Optional, ENV_MODE=dev일 때만 체크
    REDIS_USER: Optional[str] = None
    REDIS_PASSWORD: Optional[str] = None

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    JWT_ACCESS_TOKEN_EXPIRE_HOURS: int

    # SSH
    SSH_HOST: str
    SSH_PORT: int
    SSH_USER: str
    SSH_KEY_PATH: str
    RDS_ENDPOINT: str
    RDS_PORT: int
    LOCAL_BIND_PORT: int
    LOCAL_BIND_HOST: str

    # 쿠키 설정
    COOKIE_SECURE: bool  # HTTPS에서만 전송 (개발 환경에서는 .env를 False로 설정)

    # 초대 코드 설정
    INVITE_CODE_EXPIRE_HOURS: int = 24  # 초대 코드 만료 시간 (시간 단위)

    OPENAI_API_KEY: str | None = None
    OPENAI_API_BASE: str | None = None
    OPENAI_MODEL: str | None = "gpt-5-mini"

    NOTION_API_KEY: str | None = None
    GITHUB_API_TOKEN: str | None = None
    SLACK_BOT_TOKEN: str | None = None
    DEFAULT_SUMMARY_CHANNEL: str | None = None
    DISCORD_WEBHOOK_URL: str | None = None
    DISCORD_BOT_TOKEN: str | None = None

    SSAFY_CLIENT_ID: str
    SSAFY_CLIENT_SECRET: str
    SSAFY_REDIRECT_URI: str
    SSAFY_TOKEN_URL: str
    SSAFY_USERINFO_URL: str
    SSAFY_AUTH_URL: str
    SSAFY_USER_API_BASE: str
    SSAFY_API_KEY: str
    
    # Upstage 설정
    UPSTAGE_API_KEY: str | None = None
    
    # Pinecone 설정
    PINECONE_API_KEY: str | None = None
    PINECONE_ENVIRONMENT: str | None = None
    PINECONE_INDEX_NAME: str | None = None

    # JIRA 설정
    JIRA_SERVER: Optional[str] = None
    JIRA_EMAIL: Optional[str] = None
    JIRA_API_TOKEN: Optional[str] = None
    JIRA_PROJ_NAME: Optional[str] = None

    # Mattermost 설정
    MATTERMOST_API_URL: Optional[str] = None
    MATTERMOST_URL: Optional[str] = None
    MATTERMOST_BOT_TOKEN: Optional[str] = None

    # Langsmith 설정
    LANGSMITH_TRACING: str | None = None
    LANGSMITH_ENDPOINT: str | None = None
    LANGSMITH_API_KEY: str | None = None
    LANGSMITH_PROJECT: str | None = None

    class Config:
        env_file = f".env.{ENV}"
        env_file_encoding = "utf-8"


@lru_cache()
def get_setting() -> Settings:
    settings = Settings()

    if ENV == "dev":
        missing = [k for k in ["REDIS_USER", "REDIS_PASSWORD"] if getattr(settings, k) is None]
        if missing:
            raise ValueError(f"Missing Redis credentials in {ENV}: {missing}")

    return settings

settings = get_setting()