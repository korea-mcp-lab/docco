from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.users import User


async def get_user_by_user_id(db: AsyncSession, user_id: str) -> User | None:
    """userId로 User 조회"""
    stmt = select(User).where(User.userId == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    user_id: str,
    name: str,
    email: str,
    edu: str,
    ent_regn: str,
    clss: str
) -> User:
    """새 User 생성"""
    db_user = User(
        userId=user_id,
        name=name,
        email=email,
        edu=edu,
        entRegn=ent_regn,
        clss=clss
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return db_user


async def update_user(
    db: AsyncSession,
    db_user: User,
    name: str,
    email: str,
    edu: str,
    ent_regn: str,
    clss: str
) -> User:
    """User 정보 업데이트"""
    db_user.name = name
    db_user.email = email
    db_user.edu = edu
    db_user.entRegn = ent_regn
    db_user.clss = clss
    await db.commit()
    await db.refresh(db_user)
    return db_user


