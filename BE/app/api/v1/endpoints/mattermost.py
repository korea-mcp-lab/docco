from typing import Optional

from app.utils.encryption import encrypt_value
from app.utils.mattermost_client import MattermostClient
from app.schemas.mattermost import SummarizeRequest, SummarizeResponse, ChatHistoryItem
from app.core.config import get_setting, Settings
from fastapi import APIRouter, Form, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.crud import crud_team

router = APIRouter(
    tags=["Mattermost"]
)


# --- Dependency (의존성 주입) ---
def get_mattermost_client(
        request: Request,
        settings: Settings = Depends(get_setting)
) -> MattermostClient:
    # app.state.mattermost_http_client는 main.py의 lifespan에서 생성됩니다.
    http_client = request.app.state.mattermost_http_client
    return MattermostClient(
        http_client=http_client,
        token=settings.MATTERMOST_BOT_TOKEN
    )

# --- Endpoint 1: 슬래시 명령어 (Form 데이터) ---
@router.post(
    "/save-channel",
    tags=["Mattermost"],
    summary="Mattermost 슬래시 명령어 (채널 등록)"
)
async def handle_register_channel(
    db: AsyncSession = Depends(get_db_session),
    channel_id: str = Form(...),
    user_id: str = Form(...),
    user_name: str = Form(...),
    channel_name: str = Form(...),
    text: Optional[str] = Form(None)
):
    print(f"--- Mattermost 채널 등록 시도 ---")
    print(f"  - 사용자: {user_name} ({user_id})")
    print(f"  - 채널: {channel_name} ({channel_id})")
    print(f"  - 입력된 text: {text}")

    if not text:
        return {
            "response_type": "ephemeral",
            "text": "❌ 팀 이름을 입력해야 합니다.\n예: `/register 백엔드팀`"
        }

    # 첫 단어 = 팀이름
    team_code = text.strip()

    # 1) 팀 조회
    docco_team = await crud_team.get_team_by_project_name(db, team_code)
    print(f"팀 정보 : {docco_team.teamCode}")
    if not docco_team:
        return {
            "response_type": "ephemeral",
            "text": f"❌ 등록 실패: 팀 `{team_code}` 을(를) 찾을 수 없습니다."
        }

    print(f"  - 조회된 팀: {docco_team.projectName} (team_id={docco_team.id})")

    # 3) Token 테이블에 channel_id 저장/업데이트
    from app.models.tokens import Token, TokenSource
    from sqlalchemy import select

    stmt = select(Token).where(
        Token.teamId == docco_team.id,
        Token.source == TokenSource.MATTERMOST
    )
    result = await db.execute(stmt)
    existing_token: Token = result.scalar_one_or_none()

    if existing_token:
        # UPDATE
        existing_token.channel_id = encrypt_value(channel_id)
        await db.commit()
        message_action = "업데이트"
    else:
        # INSERT
        new_token = Token(
            teamId=docco_team.id,
            source=TokenSource.MATTERMOST,
            channel_id=encrypt_value(channel_id)
        )
        db.add(new_token)
        await db.commit()
        message_action = "등록"

    print(f"  - Token {message_action} 완료 (teamId={docco_team.id}, channel_id={channel_id})")

    # 4) 응답 반환
    return {
        "response_type": "ephemeral",
        "text": (
            f"✅ Mattermost 채널 등록 완료!\n"
            f"   - 팀명: **{docco_team.projectName}**\n"
            f"   - 채널명: **{channel_name}**\n"
            f"   - 채널 ID가 Docco에 성공적으로 **{message_action}** 되었습니다."
        )
    }

# --- Endpoint 2: AI Agent 요약 요청 (JSON) ---
@router.post("/summarize",
             tags=["Mattermost"],
             summary="AI Agent가 채널 채팅 내역을 요청",
             response_model=SummarizeResponse)
async def summarize_channel(
        request: SummarizeRequest,
        mm_client: MattermostClient = Depends(get_mattermost_client)
):
    """
    AI Agent가 이 엔드포인트를 호출하여 특정 채널의 요약을 요청합니다.
    (Agent는 먼저 DB에서 "회의 채널" 같은 별칭을 channel_id로 변환해야 함)
    """
    channel_id = request.channel_id

    posts = await mm_client.get_all_channel_posts(channel_id)

    posts_data = []
    for post in posts:
        if not post.get("type", "").startswith("system_"):
            posts_data.append(ChatHistoryItem(
                user_id=post.get("user_id", ""),
                message=post.get("message", ""),
                create_at=post.get("create_at", 0)
            ))

    return SummarizeResponse(
        channel_id=channel_id,
        post_count=len(posts_data),
        chat_history=posts_data
    )