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
    
    # 초대 코드 설정
    INVITE_CODE_EXPIRE_HOURS: int = 24  # 초대 코드 만료 시간 (시간 단위)
    
    class Config:
        env_file = ".env"

# 캐싱된 Settings 인스턴스를 반환하는 함수
@lru_cache()
def get_setting():
    return Settings()