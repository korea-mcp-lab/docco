# BE/app/api/v1/endpoints/mattermost.py

from fastapi import APIRouter, Form, Depends, Request
from app.utils.mattermost_client import MattermostClient
from app.schemas.mattermost import SummarizeRequest, SummarizeResponse, ChatHistoryItem
from app.core.config import get_setting, Settings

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
             summary="Mattermost 슬래시 명령어 (채널 등록)")
async def handle_register_channel(
        # Mattermost가 'application/x-www-form-urlencoded'로 전송하므로 Form 사용
        channel_id: str = Form(...),
        team_id: str = Form(...),
        user_id: str = Form(...),
        user_name: str = Form(...)
):
    """
    Mattermost 슬래시 명령어를 받아, 채널 ID와 사용자 ID를
    서비스 DB에 저장하는 로직을 처리합니다.
    """
    print("--- Mattermost 슬래시 명령어 수신 ---")
    print(f"  - 실행 사용자 (ID): {user_name} ({user_id})")
    print(f"  - 채널 ID (저장 대상): {channel_id}")
    print(f"  - 팀 ID: {team_id}")

    # [TODO] /crud 디렉토리의 함수를 호출하여 DB에 저장
    # 예: await crud.mattermost.register_channel(db, user_id=user_id, channel_id=channel_id)

    # Mattermost에 즉시 응답 (ephemeral = 나에게만 보임)
    response_payload = {
        "response_type": "ephemeral",
        "text": f"✅ 현재 채널(ID: {channel_id})이 Dokko AI 서비스에 성공적으로 등록되었습니다."
    }
    return response_payload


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

    # 의존성 주입으로 받은 클라이언트를 사용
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