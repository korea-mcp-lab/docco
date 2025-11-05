import redis
from ..core.config import get_setting

settings = get_setting()

# Redis 클라이언트 생성 (싱글톤 패턴)
redis_client: redis.Redis | None = None


def get_redis_client() -> redis.Redis:
    """Redis 클라이언트 반환 (싱글톤)"""
    global redis_client
    if redis_client is None:
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            decode_responses=True  # 자동으로 bytes를 str로 변환
        )
    return redis_client

