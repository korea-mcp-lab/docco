# pydantic의 BaseSettings를 상속한 Settings 클래스는 .env에 정의한 데이터베이스 환경 정보를 가져와 변수에 저장한다.
# @lru_cache()를 통해 Settings 클래스의 데이터를 캐싱하고 최초 클래스 인스턴스 생성 이후로 캐싱된 인스턴스를 반환한다.

from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional
import os


ENV_MODE = os.getenv("ENV_MODE")  # dev, None 등
print("ENV_MODE : " + ENV_MODE)
class Settings(BaseSettings):
    # MySQL 필수
    MYSQL_HOST: str
    MYSQL_PORT: int
    MYSQL_DATABASE: str
    MYSQL_USER: str
    MYSQL_PASSWORD: str

    # Redis HOST/PORT는 항상 필수
    REDIS_HOST: str
    REDIS_PORT: int

    # Redis USER/PASSWORD는 Optional, ENV_MODE=dev일 때만 체크
    REDIS_USER: Optional[str] = None
    REDIS_PASSWORD: Optional[str] = None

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