from redis.asyncio import Redis
from redis.asyncio.connection import ConnectionPool
from app.core.config import get_setting

settings = get_setting()

# Redis 클라이언트 생성 (싱글톤 패턴)
redis_client: Redis | None = None
redis_pool: ConnectionPool | None = None


async def get_redis_client() -> Redis:
    """Redis 클라이언트 반환 (싱글톤, 비동기)"""
    global redis_client, redis_pool
    if redis_client is None:
        redis_pool = ConnectionPool(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            username=settings.REDIS_USER,
            password=settings.REDIS_PASSWORD,
            decode_responses=True,
        )

        redis_client = Redis(connection_pool=redis_pool)
    return redis_client

