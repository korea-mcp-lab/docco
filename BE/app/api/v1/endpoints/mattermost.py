from typing import Optional
from app.utils.mattermost_client import MattermostClient
from app.schemas.mattermost import SummarizeRequest, SummarizeResponse, ChatHistoryItem
from app.core.config import get_setting, Settings
from fastapi import APIRouter, Form, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.crud import crud_mattermost

from app.crud.crud_mattermost import get_user_by_email
from app.crud.crud_mattermost import link_user_and_register_team_channel
from app.models.mattermost_registraction import MattermostRegistration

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
@router.post("/save-channel",
             tags=["Mattermost"],
             summary="Mattermost 슬래시 명령어 (채널 등록)")
async def handle_register_channel(
    db: AsyncSession = Depends(get_db_session),
    mm_client: MattermostClient = Depends(get_mattermost_client),
    channel_id: str = Form(...),
    team_id: str = Form(...),
    user_id: str = Form(...),  # Mattermost 유저 ID (예: "utn7er...")
    user_name: str = Form(...),  # Mattermost 유저명
    channel_name: str = Form(...),  # Mattermost 채널명
    text: Optional[str] = Form(None)  # 사용자가 입력한 별칭 (예: /register my-alias)
):
    """
        [어드민 봇 전용]
        /register [별칭]

        봇이 API로 사용자의 이메일을 자동 조회하여 Docco 계정과 연동합니다.
        [별칭]이 제공되면 해당 별칭으로, 없으면 채널 기본 이름으로 등록합니다.
    """
    print(f"--- Mattermost 연동/등록 시도 (어드민 모드) ---")
    print(f"  - MM 사용자: {user_name} (mm_id: {user_id})")
    print(f"  - 채널: {channel_name} (channel_id: {channel_id})")
    print(f"  - 입력된 별칭: {text}")

    # --- 1. text 파라미터 파싱 ---
    parts = text.strip().split(maxsplit=1)
    if not parts:
        return {
            "response_type": "ephemeral",
            "text": "❌ 등록 실패: Docco 팀 초대 코드를 입력해야 합니다.\n"
                    "   (사용법: `/register [초대코드] [별칭]`)"
        }

    docco_invite_code = parts[0]
    alias_text = parts[1] if len(parts) > 1 else None  # 별칭은 선택 사항

    print(f"  - MM 사용자: {user_name} (mm_id: {user_id})")
    print(f"  - Docco 초대 코드: {docco_invite_code}")
    print(f"  - 입력된 별칭: {alias_text}")

    try:
        # --- 2. 봇이 API로 사용자의 이메일 조회 (변경 없음) ---
        user_profile = await mm_client.get_user_profile(user_id)
        if not user_profile or not user_profile.get("email"):
            raise Exception("봇이 어드민 권한이 없거나 API로 이메일을 조회할 수 없습니다.")

        docco_email = user_profile.get("email")
        print(f"  - 조회된 이메일: {docco_email}")

        # --- 3. [수정] 새 CRUD 함수 호출 (inviteCode 사용) ---
        registration = await crud_mattermost.link_user_and_register_team_channel(
            db=db,
            mm_user_id=user_id,
            docco_email=docco_email,
            docco_invite_code=docco_invite_code,
            channel_id=channel_id,
            mm_team_id=team_id,
            channel_name=channel_name,
            alias_text=alias_text
        )

        response_payload = {
            "response_type": "ephemeral",
            "text": f"✅ 계정 자동 연결 성공! (Mattermost: {user_name} <-> Docco: {docco_email})\n"
                    f"✅ '{registration.team.projectName}' 팀의 채널을 **'{registration.alias}'** 별칭으로 등록(업데이트)했습니다."
        }
        return response_payload

    except Exception as e:
        print(f"[에러] {str(e)}")
        return {
            "response_type": "ephemeral",
            "text": f"❌ 채널 등록 실패: {str(e)}"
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