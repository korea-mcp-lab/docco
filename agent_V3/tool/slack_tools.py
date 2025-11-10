"""
Slack Tools - Slack SDK를 활용한 채널 데이터 읽기 및 메시지 전송
"""
import os
from typing import Optional
from langchain_core.tools import tool
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from dotenv import load_dotenv

load_dotenv()


def get_channel_id(client: WebClient, channel_name: str) -> Optional[str]:
    """채널 이름으로 채널 ID 찾기"""
    try:
        # '#' 제거
        channel_name = channel_name.lstrip('#')
        
        # 공개 채널과 비공개 채널 모두 조회
        result = client.conversations_list(types="public_channel,private_channel")
        
        for channel in result["channels"]:
            if channel["name"] == channel_name:
                return channel["id"]
        
        return None
    except Exception:
        return None


@tool
def slack_send_message(
    message: str,
    channel: Optional[str] = None,
    token: Optional[str] = None
) -> str:
    """Slack 채널에 메시지를 전송합니다.
    
    Args:
        message: 전송할 메시지 내용
        channel: 메시지를 전송할 채널 이름 (예: general 또는 #general) 또는 채널 ID (예: C1234567890)
        token: Slack Bot Token. .env의 SLACK_BOT_TOKEN을 사용하려면 생략 가능
    
    Returns:
        전송 결과 메시지
    """
    try:
        # token이 없으면 환경변수에서 가져오기
        bot_token = token or os.getenv("SLACK_BOT_TOKEN")
        target_channel = channel or os.getenv("DEFAULT_SUMMARY_CHANNEL")
        
        if not bot_token:
            return "❌ Slack Bot Token이 제공되지 않았습니다. token 파라미터를 제공하거나 .env에 SLACK_BOT_TOKEN을 설정하세요."
        
        if not target_channel:
            return "❌ 채널이 제공되지 않았습니다. channel 파라미터를 제공하거나 .env에 DEFAULT_SUMMARY_CHANNEL을 설정하세요."
        
        client = WebClient(token=bot_token)
        
        # 채널 이름을 ID로 변환 (C로 시작하지 않으면 이름으로 간주)
        if not target_channel.startswith('C'):
            channel_id = get_channel_id(client, target_channel)
            if not channel_id:
                return f"❌ 채널을 찾을 수 없습니다: {target_channel}\n" \
                       f"💡 Tip: 채널 ID를 직접 입력하세요. (Slack에서 채널 우클릭 → '링크 복사' → 마지막 부분이 채널 ID)"
            target_channel = channel_id
        
        response = client.chat_postMessage(
            channel=target_channel,
            text=message
        )
        
        channel_info = response.get('channel', target_channel)
        return f"✅ Slack 메시지 전송 성공 (채널 ID: {channel_info})\n메시지: {message[:50]}..."
        
    except SlackApiError as e:
        error_code = e.response['error']
        
        if error_code == 'missing_scope':
            needed = e.response.get('needed', 'chat:write')
            return f"❌ Slack Bot 권한 부족: '{needed}' 권한이 필요합니다.\n\n" \
                   f"⚠️ 중요: 권한 추가 후 반드시 다음 작업 필요:\n" \
                   f"1. https://api.slack.com/apps 접속\n" \
                   f"2. 해당 App 선택\n" \
                   f"3. 'OAuth & Permissions' 메뉴\n" \
                   f"4. 'Reinstall to Workspace' 버튼 클릭 ⭐\n" \
                   f"5. 새로 발급된 'Bot User OAuth Token' 복사\n" \
                   f"6. .env 파일의 SLACK_BOT_TOKEN을 새 토큰으로 교체\n" \
                   f"7. 애플리케이션 재시작\n\n" \
                   f"필요한 권한: {needed}"
        elif error_code == 'channel_not_found':
            return f"❌ 채널을 찾을 수 없습니다: {target_channel}\n" \
                   f"💡 채널 ID 확인 방법: Slack 채널 우클릭 → '링크 복사' → URL의 마지막 부분"
        elif error_code == 'not_in_channel':
            return f"❌ Bot이 채널에 추가되지 않았습니다.\n" \
                   f"해당 채널에서 '/invite @your_bot_name' 명령어 실행 필요"
        elif error_code == 'invalid_auth':
            return "❌ Slack Bot Token이 유효하지 않습니다. 토큰을 확인하세요."
        else:
            return f"❌ Slack API 오류: {error_code}"
    except Exception as e:
        return f"❌ Slack 메시지 전송 중 오류: {str(e)}"


@tool
def slack_get_messages(
    limit: int = 50,
    channel: Optional[str] = None,
    token: Optional[str] = None
) -> str:
    """Slack 채널의 최근 메시지를 조회합니다.
    
    Args:
        limit: 가져올 메시지 수 (기본값: 50, 최대: 100)
        channel: 메시지를 조회할 채널 이름 (예: general) 또는 채널 ID (예: C1234567890)
        token: Slack Bot Token. .env의 SLACK_BOT_TOKEN을 사용하려면 생략 가능
    
    Returns:
        조회된 메시지 목록
    """
    try:
        # token이 없으면 환경변수에서 가져오기
        bot_token = token or os.getenv("SLACK_BOT_TOKEN")
        target_channel = channel or os.getenv("DEFAULT_SUMMARY_CHANNEL")
        
        if not bot_token:
            return "❌ Slack Bot Token이 제공되지 않았습니다."
        
        if not target_channel:
            return "❌ 채널이 제공되지 않았습니다."
        
        client = WebClient(token=bot_token)
        
        # 채널 이름을 ID로 변환
        if not target_channel.startswith('C'):
            channel_id = get_channel_id(client, target_channel)
            if not channel_id:
                return f"❌ 채널을 찾을 수 없습니다: {target_channel}\n" \
                       f"💡 Tip: 채널 ID를 직접 입력하세요.\n" \
                       f"채널 ID 확인: Slack 채널 우클릭 → '링크 복사' → URL 끝의 C로 시작하는 부분"
            target_channel = channel_id
        
        # 메시지 조회
        response = client.conversations_history(
            channel=target_channel,
            limit=min(limit, 100)  # 최대 100개로 제한
        )
        
        messages = response['messages']
        
        if not messages:
            return f"📬 채널에 메시지가 없습니다. (채널 ID: {target_channel})"
        
        result = f"📬 최근 {len(messages)}개의 메시지 (채널 ID: {target_channel}):\n\n"
        
        # 사용자 정보 캐시
        user_cache = {}
        
        for msg in messages:
            user_id = msg.get('user', 'Unknown')
            
            # 사용자 이름 조회 (캐시 사용)
            if user_id not in user_cache:
                try:
                    user_info = client.users_info(user=user_id)
                    user_cache[user_id] = user_info['user']['real_name'] or user_info['user']['name']
                except:
                    user_cache[user_id] = user_id
            
            username = user_cache[user_id]
            text = msg.get('text', '')
            timestamp = msg.get('ts', '')
            
            result += f"• [{username}]: {text[:100]}"
            if len(text) > 100:
                result += "..."
            result += "\n"
        
        return result
        
    except SlackApiError as e:
        error_code = e.response['error']
        
        if error_code == 'missing_scope':
            needed = e.response.get('needed', 'channels:history, groups:history')
            return f"❌ Slack Bot 권한 부족: '{needed}' 권한이 필요합니다.\n\n" \
                   f"⚠️ 권한 추가 후 필수 작업:\n" \
                   f"1. https://api.slack.com/apps 접속\n" \
                   f"2. 해당 App 선택\n" \
                   f"3. 'OAuth & Permissions' → 'Scopes' 섹션에서 권한 추가:\n" \
                   f"   - channels:history (공개 채널 메시지 조회)\n" \
                   f"   - groups:history (비공개 채널 메시지 조회)\n" \
                   f"   - channels:read (채널 목록 조회)\n" \
                   f"   - users:read (사용자 정보 조회)\n" \
                   f"4. 🔴 'Reinstall to Workspace' 버튼 클릭 (필수!)\n" \
                   f"5. 새로 발급된 토큰으로 .env 파일 업데이트\n" \
                   f"6. Streamlit 앱 재시작\n\n" \
                   f"현재 부족한 권한: {needed}"
        elif error_code == 'channel_not_found':
            return f"❌ 채널을 찾을 수 없습니다: {target_channel}\n" \
                   f"💡 채널 ID를 직접 사용해보세요. (예: C1234567890)"
        elif error_code == 'not_in_channel':
            return f"❌ Bot이 채널에 추가되지 않았습니다.\n" \
                   f"Slack 채널에서 '/invite @your_bot_name' 실행"
        elif error_code == 'invalid_auth':
            return "❌ Slack Bot Token이 유효하지 않습니다.\n" \
                   f"💡 새 토큰으로 .env 파일을 업데이트했나요?"
        else:
            return f"❌ Slack API 오류: {error_code}\n상세: {e.response}"
    except Exception as e:
        return f"❌ Slack 메시지 조회 중 오류: {str(e)}"
