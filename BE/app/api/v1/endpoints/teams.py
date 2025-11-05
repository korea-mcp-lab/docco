from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from app.db.session import get_db_session
from app.crud import crud_team
from app.models.users import User
from app.core.auth import get_current_user


router = APIRouter(
    tags=["teams"],
    responses={404: {"description": "Not found"}}
)


# Request/Response 모델
class TeamCreateRequest(BaseModel):
    teamCode: str
    projectName: str


class TeamJoinRequest(BaseModel):
    inviteCode: str


class TeamResponse(BaseModel):
    id: int
    teamCode: str
    projectName: str
    inviteCode: str

    class Config:
        from_attributes = True


@router.post("/", response_model=TeamResponse)
async def create_team(
    request: TeamCreateRequest,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """
    팀 생성
    - teamCode와 projectName을 입력받아 새 팀 생성
    - 생성한 사람을 자동으로 팀에 추가
    - 초대 코드 자동 생성
    """
    try:
        # teamCode 중복 체크
        existing_team = await crud_team.get_team_by_team_code(db, request.teamCode)
        if existing_team:
            raise HTTPException(status_code=400, detail="이미 존재하는 팀 코드입니다.")
        
        # 팀 생성
        db_team = await crud_team.create_team(
            db, 
            team_code=request.teamCode,
            project_name=request.projectName
        )
        
        # 생성한 사람을 팀에 추가 (current_user는 이미 인증된 사용자)
        await crud_team.add_user_to_team(db, current_user, db_team)
        
        return TeamResponse(
            id=db_team._id,
            teamCode=db_team.teamCode,
            projectName=db_team.projectName,
            inviteCode=db_team.inviteCode
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        print(f"❌ 팀 생성 오류: {e}")
        raise HTTPException(status_code=500, detail=f"팀 생성 중 오류가 발생했습니다: {str(e)}")


@router.post("/join", response_model=TeamResponse)
async def join_team(
    request: TeamJoinRequest,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """
    초대 코드로 팀 가입
    - inviteCode를 입력받아 해당 팀에 사용자 추가
    """
    try:
        # 초대 코드로 팀 조회
        db_team = await crud_team.get_team_by_invite_code(db, request.inviteCode)
        if not db_team:
            raise HTTPException(status_code=404, detail="유효하지 않은 초대 코드입니다.")
        
        # 이미 팀에 속해있는지 확인
        user_id_val = current_user._id
        stmt = select(User).where(User._id == user_id_val).options(selectinload(User.teams))
        result = await db.execute(stmt)
        user_with_teams = result.scalar_one()
        
        if db_team in user_with_teams.teams:
            raise HTTPException(status_code=400, detail="이미 해당 팀에 속해 있습니다.")
        
        # 팀에 추가
        await crud_team.add_user_to_team(db, current_user, db_team)
        
        return TeamResponse(
            id=db_team._id,
            teamCode=db_team.teamCode,
            projectName=db_team.projectName,
            inviteCode=db_team.inviteCode
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        print(f"❌ 팀 가입 오류: {e}")
        raise HTTPException(status_code=500, detail=f"팀 가입 중 오류가 발생했습니다: {str(e)}")


@router.get("/{team_id}", response_model=TeamResponse)
async def get_team(
    team_id: int,
    db: AsyncSession = Depends(get_db_session)
):
    """
    팀 정보 조회
    """
    db_team = await crud_team.get_team_by_id(db, team_id)
    if not db_team:
        raise HTTPException(status_code=404, detail="팀을 찾을 수 없습니다.")
    
    return TeamResponse(
        id=db_team._id,
        teamCode=db_team.teamCode,
        projectName=db_team.projectName,
        inviteCode=db_team.inviteCode
    )


@router.get("/my/list", response_model=list[TeamResponse])
async def get_my_teams(
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """
    내가 속한 팀 목록 조회
    """
    # user.teams 접근 시 lazy loading 방지
    user_id_val = current_user._id
    stmt = select(User).where(User._id == user_id_val).options(selectinload(User.teams))
    result = await db.execute(stmt)
    user_with_teams = result.scalar_one()
    
    teams = [
        TeamResponse(
            id=team._id,
            teamCode=team.teamCode,
            projectName=team.projectName,
            inviteCode=team.inviteCode
        )
        for team in user_with_teams.teams
    ]
    
    return teams

