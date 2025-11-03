from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from ..core.config import get_setting
    
settings = get_setting()
    
SQLALCHEMY_DATABASE_URL = 'mysql+asyncmy://{}:{}@{}:{}/{}'.format(
    settings.MYSQL_USER,
    settings.MYSQL_PASSWORD,
    settings.MYSQL_HOST,
    settings.MYSQL_PORT,
    settings.MYSQL_DATABASE,
)

db_engine = create_async_engine(
    SQLALCHEMY_DATABASE_URL,
    echo=True, # 개발 시 쿼리 로그 확인
    pool_pre_ping=True
)

AsyncSessionFactory = sessionmaker(
    bind=db_engine, 
    class_=AsyncSession, # 비동기 세션 클래스 지정
    autocommit=False, 
    autoflush=False
)

async def get_db_session() -> AsyncSession:
    """
    API 엔드포인트에서 사용할 비동기 DB 세션 의존성 함수.
    """
    async with AsyncSessionFactory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()