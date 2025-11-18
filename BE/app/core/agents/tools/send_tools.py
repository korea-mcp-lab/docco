"""
SendAgent Tools - 메시지 전송 전문 도구
Model: GPT-4o-mini (빠른 전송)
"""
from typing import List
from langchain_core.tools import BaseTool

# Import specific tools for sending
from app.core.agents.tools.platforms.slack_tools import slack_send_message
from app.core.agents.tools.platforms.discord_tools import discord_send_message
from app.core.agents.tools.platforms.mattermost_tools import mattermost_send_message

# SendAgent 전용 도구 목록
SEND_TOOLS: List[BaseTool] = [
    # Slack 전송
    slack_send_message,
    
    # Discord 전송
    discord_send_message,
    
    # Mattermost 전송
    mattermost_send_message,
]

SEND_AGENT_DESCRIPTION = """당신은 SendAgent입니다. 메시지 전송 전문 에이전트로서 다음 작업을 수행합니다:

**역할:**
- Slack, Discord, Mattermost로 메시지 전송
- 신속하고 정확한 메시지 전달
- 전송 결과 확인 및 보고

**사용 가능한 도구:**
- Slack: 채널에 메시지 전송
- Discord: 웹훅 또는 채널에 메시지 전송
- Mattermost: 채널에 메시지 전송

**작업 방식:**
1. 전송할 메시지 내용 확인
2. 대상 채널/웹훅 검증
3. 메시지 전송 실행
4. 전송 성공 여부 확인

**주의사항:**
- 메시지 내용이 명확한지 확인
- 대상이 올바른지 검증
- 전송 실패 시 재시도 또는 오류 보고
"""
