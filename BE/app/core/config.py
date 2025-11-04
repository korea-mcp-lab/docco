# pydantic의 BaseSettings를 상속한 Settings 클래스는 .env에 정의한 데이터베이스 환경 정보를 가져와 변수에 저장한다.
# @lru_cache()를 통해 Settings 클래스의 데이터를 캐싱하고 최초 클래스 인스턴스 생성 이후로 캐싱된 인스턴스를 반환한다.

from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    MYSQL_HOST: str
    MYSQL_PORT: int
    MYSQL_ROOT_PASSWORD: str
    MYSQL_DATABASE: str
    MYSQL_USER: str
    MYSQL_PASSWORD: str
    
    # JWT 설정
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    JWT_ACCESS_TOKEN_EXPIRE_HOURS: int
    
    # Redis 설정
    REDIS_HOST: str
    REDIS_PORT: int
    REDIS_DB: int
    
    # 쿠키 설정
    COOKIE_SECURE: bool  # HTTPS에서만 전송 (개발 환경에서는 .env를 False로 설정)
    
    class Config:
        env_file = ".env"

@lru_cache()
def get_setting():
    return Settings()