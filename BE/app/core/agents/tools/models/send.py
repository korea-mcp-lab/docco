# models/send.py
from pydantic import BaseModel, Field
from typing import Literal


class SendToolCall(BaseModel):
    """
    LLM이 반드시 생성해야 하는 구조화된 ToolCall 모델.
    JSON이 아닌 Pydantic 구조이므로 파싱 오류 X
    """

    tool: Literal[
        "discord_send_message",
        "slack_send_message",
        "mattermost_send_message"
    ] = Field(..., description="실행할 Tool 이름")

    team_id: int = Field(..., description="Team ID")
    message: str = Field(..., description="전송할 메시지")
