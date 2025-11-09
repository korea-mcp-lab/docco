import uvicorn
from fastapi import FastAPI, Form, Response

# ----------------------------------------------------------------------
# 1. FastAPI 애플리케이션 생성
# ----------------------------------------------------------------------
# (이것이 MCP 서버의 본체입니다.
# Intro to FastAPI Best Practice.txt 에 따라 FastAPI를 사용합니다.)
app = FastAPI(
    title="Mattermost MCP Server",
    description="Handles Mattermost slash commands and AI agent tools."
)


# ----------------------------------------------------------------------
# 2. 슬래시 명령어 처리 엔드포인트
# ----------------------------------------------------------------------
# 사용자가 요청한 경로: /api/v1/mm/save-channel
# Mattermost는 이 URL로 POST 요청을 보냅니다.
@app.post("/api/v1/mm/save-channel")
async def handle_register_channel(
        # Mattermost가 'application/x-www-form-urlencoded'로 데이터를 보내므로
        # Pydantic 모델이 아닌 Form(...)을 사용하여 데이터를 파싱합니다.
        # 변수 이름(예: channel_id)은 Mattermost가 보내주는 'key'와 정확히 일치해야 합니다.
        channel_id: str = Form(...),
        team_id: str = Form(...),
        user_id: str = Form(...),
        user_name: str = Form(...),
        command: str = Form(...),
        response_url: str = Form(...)  # 응답을 보낼 때 사용할 수 있는 URL
        # text: str = Form(None) # (선택 사항) /register <별칭> 처럼 추가 텍스트를 받으려면
):
    """
    Mattermost 슬래시 명령어를 받아, 채널 ID와 사용자 ID를
    서비스 DB에 저장하는 로직을 처리합니다.
    """

    # [1/3] 서버 로그에 수신된 정보 출력 (디버깅용)
    print("--- Mattermost 슬래시 명령어 수신 ---")
    print(f"  - 실행 사용자 (ID): {user_name} ({user_id})")
    print(f"  - 채널 ID (저장 대상): {channel_id}")
    print(f"  - 팀 ID: {team_id}")
    print(f"  - 명령어: {command}")

    # -----------------------------------------------------------------
    # [2/3] TODO: 여기에 서비스 DB 저장 로직을 구현합니다.
    # -----------------------------------------------------------------
    # 예시:
    # db_client = get_database_connection()
    # await db_client.save_channel_registration(
    #     user_id=user_id,
    #     channel_id=channel_id,
    #     team_id=team_id
    # )
    # print("  - DB 저장 완료.")
    # -----------------------------------------------------------------

    # [3/3] Mattermost 채널에 "확인" 메시지 응답
    # Mattermost는 이 JSON 응답을 받아 명령어 사용자에게만 보여줍니다.
    # (Intro to FastAPI Best Practice.txt 에 따라
    #  수동으로 모델을 만들지 않고 딕셔너리를 반환합니다.)
    response_payload = {
        "response_type": "ephemeral",  # "ephemeral" = 나에게만 보이는 응답
        "text": f"✅ 현재 채널(ID: {channel_id})이 Dokko AI 서비스에 성공적으로 등록되었습니다."
    }

    return response_payload


# ----------------------------------------------------------------------
# 3. (선택 사항) 루트 엔드포인트 (헬스 체크용)
# ----------------------------------------------------------------------
@app.get("/")
def read_root():
    return {"status": "MCP Server is running"}


# ----------------------------------------------------------------------
# 4. 서버 실행 (테스트용)
# ----------------------------------------------------------------------
if __name__ == "__main__":
    # 이 파일을 직접 실행하면 Uvicorn 서버가 8000번 포트에서 시작됩니다.
    # (Intro to FastAPI Best Practice.txt 에서 언급된 Gunicorn/Uvicorn)
    print("MCP 서버를 'http://127.0.0.1:8000'에서 시작합니다...")
    uvicorn.run(app, host="127.0.0.1", port=8000)