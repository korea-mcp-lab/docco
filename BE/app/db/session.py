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
    echo=True, 
    pool_pre_ping=True
)

AsyncSessionFactory = sessionmaker(
    bind=db_engine, 
    class_=AsyncSession, 
    autocommit=False, 
    autoflush=False,
    expire_on_commit=False, # 매우매우 중요한 녀석
)

async def get_db_session():
    async with AsyncSessionFactory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()