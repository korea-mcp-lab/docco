from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional
import os

ENV_MODE = os.getenv("ENV_MODE")  # dev, None 등
print("ENV_MODE : ", ENV_MODE)

class Settings(BaseSettings):
    # MySQL 필수
    MYSQL_HOST: str
    MYSQL_PORT: int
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

    SSAFY_CLIENT_ID: str
    SSAFY_CLIENT_SECRET: str
    SSAFY_REDIRECT_URI: str
    SSAFY_TOKEN_URL: str
    SSAFY_USERINFO_URL: str
    SSAFY_AUTH_URL: str
    SSAFY_USER_API_BASE: str
    SSAFY_API_KEY: str

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    # Redis HOST/PORT는 항상 필수
    REDIS_HOST: str
    REDIS_PORT: int

    # Redis USER/PASSWORD는 Optional, ENV_MODE=dev일 때만 체크
    REDIS_USER: Optional[str] = None
    REDIS_PASSWORD: Optional[str] = None

    # JWT 설정
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    JWT_ACCESS_TOKEN_EXPIRE_HOURS: int
    
    # 쿠키 설정
    COOKIE_SECURE: bool  # HTTPS에서만 전송 (개발 환경에서는 .env를 False로 설정)
    
    # 초대 코드 설정
    INVITE_CODE_EXPIRE_HOURS: int = 24  # 초대 코드 만료 시간 (시간 단위)
    
    class Config:
        if ENV_MODE:
            env_file = f".env.{ENV_MODE}"  # .env.dev
        else:
            env_file = ".env"               # 기본 .env
        env_file_encoding = "utf-8"

@lru_cache()
def get_setting():
    settings = Settings()

    # ENV_MODE=dev일 때 Redis USER/PASSWORD 필수 체크
    if ENV_MODE == "dev":
        missing = [k for k in ["REDIS_USER","REDIS_PASSWORD"] if getattr(settings, k) is None]
        if missing:
            raise ValueError(f"Missing Redis credentials in {ENV_MODE}: {missing}")

    return settings
