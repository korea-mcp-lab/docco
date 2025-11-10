from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Optional

from app.models.users import User
from app.models.mattermost_registraction import MattermostRegistration


from app.crud import crud_team


async def get_user_by_email(
    db: AsyncSession,
    email: str
) -> Optional[User]:
  """
  Docco의 고유 이메일로 User 모델을 조회합니다.
  """
  stmt = select(User).where(User.email == email)
  result = await db.execute(stmt)
  return result.scalar_one_or_none()


# async def get_registration_by_channel_id(
#     db: AsyncSession,
#     channel_id: str
# ) -> Optional[MattermostRegistration]:
#   """Mattermost 채널 ID로 등록 정보를 조회합니다."""
#   stmt = select(MattermostRegistration).where(
#       MattermostRegistration.channel_id == channel_id
#   )
#   result = await db.execute(stmt)
#   return result.scalar_one_or_none()

# --- 2. [수정] 유틸리티 함수 ---
async def get_registration_by_team_id(
    db: AsyncSession,
    team_id: int
) -> Optional[MattermostRegistration]:
    """Docco 팀 ID로 등록 정보를 조회합니다."""
    stmt = select(MattermostRegistration).where(
        MattermostRegistration.team_id == team_id
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def link_user_and_register_team_channel(
    db: AsyncSession,
    mm_user_id: str,
    docco_email: str,
    docco_invite_code: str,  # [수정] 사용자가 입력한 초대 코드
    channel_id: str,
    mm_team_id: str,
    channel_name: str,
    alias_text: Optional[str]
) -> MattermostRegistration:
  """
  1. 이메일로 Docco 계정을 찾아 Mattermost 계정과 연결합니다.
  2. Docco 'teamCode'로 팀을 찾습니다.
  3. 사용자가 해당 팀의 멤버인지 '권한'을 확인합니다.
  4. '팀(team_id)' 기준으로 채널 등록 정보를 덮어쓰거나 생성합니다.
  """

  # --- 1단계: Docco 사용자 찾기 (변경 없음) ---
  docco_user = await get_user_by_email(db, docco_email)
  if not docco_user:
    raise Exception(f"Docco DB에서 이메일 '{docco_email}' 사용자를 찾을 수 없습니다.")

  # --- 2단계: Docco 팀 찾기 ---
  # crud_team.py의 함수 사용
  docco_team = await crud_team.get_team_by_team_code(db, docco_invite_code)
  if not docco_team:
    raise Exception(f"Docco DB에서 팀 코드 '{docco_invite_code}'를 찾을 수 없습니다.")

  # --- 3단계: [권한 확인] 사용자가 팀 멤버인지 확인 ---
  # crud_team.py의 함수 사용
  is_member = await crud_team.is_user_in_team(db, docco_user.id, docco_team.id)
  if not is_member:
    raise Exception(
      f"이 작업을 수행할 권한이 없습니다. '{docco_team.projectName}' 팀의 멤버가 아닙니다.")

  # --- 4단계: Mattermost 계정 연결 (변경 없음) ---
  if not docco_user.mm_user_id or docco_user.mm_user_id != mm_user_id:
    docco_user.mm_user_id = mm_user_id
    db.add(docco_user)

  # --- 5단계: 별칭 결정 로직 (변경 없음) ---
  final_alias = alias_text.strip() if alias_text and alias_text.strip() else channel_name

  # --- 6단계: [로직 수정] '팀 ID' 기준으로 등록 ---
  # "이 팀"이 등록한 정보가 있는지 확인합니다.
  db_registration = await get_registration_by_team_id(
      db, docco_team.id
  )

  if db_registration:
    # [업데이트]
    print(f"  - '{docco_team.projectName}' 팀의 등록 정보를 업데이트합니다.")
    db_registration.channel_id = channel_id
    db_registration.mm_team_id = mm_team_id
    db_registration.alias = final_alias
  else:
    # [생성]
    print(f"  - '{docco_team.projectName}' 팀이 신규 등록합니다.")
    db_registration = MattermostRegistration(
        channel_id=channel_id,
        mm_team_id=mm_team_id,
        alias=final_alias,
        team_id=docco_team.id  # [수정] user_id -> team_id
    )
    db.add(db_registration)

  # --- 7단계: 커밋 ---
  await db.commit()
  await db.refresh(db_registration)

  return db_registration