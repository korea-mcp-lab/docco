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
    REDIS_USER: Optional[str] = None
    REDIS_PASSWORD: Optional[str] = None

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    JWT_ACCESS_TOKEN_EXPIRE_HOURS: int

    # Cookie
    COOKIE_SECURE: bool

    # SSH
    SSH_HOST: str
    SSH_PORT: int
    SSH_USER: str
    SSH_KEY_PATH: str
    RDS_ENDPOINT: str
    RDS_PORT: int
    LOCAL_BIND_PORT: int
    LOCAL_BIND_HOST: str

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