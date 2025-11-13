"""
Slack Tools - Slack API를 활용한 메시지 전송 및 채널 관리
"""
import os
import logging
from typing import Optional
from langchain_core.tools import tool
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def get_slack_client() -> WebClient:
    """Slack WebClient 생성"""
    bot_token = os.getenv("SLACK_BOT_TOKEN")
    
    if not bot_token:
        raise ValueError("SLACK_BOT_TOKEN이 설정되지 않았습니다.")
    
    return WebClient(token=bot_token)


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
def slack_post_message(
    channel: str,
    text: str,
    token: Optional[str] = None
) -> str:
    """Slack 채널에 메시지를 전송합니다.
    
    Args:
        channel: 메시지를 전송할 채널 이름 (예: general 또는 #general) 또는 채널 ID (예: C1234567890)
        text: 전송할 메시지 내용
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
            text=text
        )
        
        channel_info = response.get('channel', target_channel)
        return f"✅ Slack 메시지 전송 성공 (채널 ID: {channel_info})\n메시지: {text[:50]}..."
        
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
def slack_list_channels(
    types: str = "public_channel",
    token: Optional[str] = None
) -> str:
    """Slack 워크스페이스의 채널 목록을 조회합니다.
    
    Args:
        types: 조회할 채널 종류 (기본값: "public_channel", 공개 채널만 조회). 
               "private_channel"을 추가하면 비공개 채널도 포함하여 조회
        token: Slack Bot Token. .env의 SLACK_BOT_TOKEN을 사용하려면 생략 가능
    
    Returns:
        채널 목록
    """
    try:
        # token이 없으면 환경변수에서 가져오기
        bot_token = token or os.getenv("SLACK_BOT_TOKEN")
        
        if not bot_token:
            return "❌ Slack Bot Token이 제공되지 않았습니다."
        
        client = WebClient(token=bot_token)
        
        # 채널 목록 조회
        result = client.conversations_list(types=types)
        
        channels = result["channels"]
        
        if not channels:
            return "📂 채널이 없습니다."
        
        channel_list = "📂 채널 목록:\n\n"
        
        for channel in channels:
            channel_list += f"• {channel['name']} (ID: {channel['id']})\n"
        
        return channel_list
        
    except SlackApiError as e:
        error_code = e.response['error']
        
        if error_code == 'missing_scope':
            needed = e.response.get('needed', 'channels:read')
            return f"❌ Slack Bot 권한 부족: '{needed}' 권한이 필요합니다.\n\n" \
                   f"⚠️ 권한 추가 후 필수 작업:\n" \
                   f"1. https://api.slack.com/apps 접속\n" \
                   f"2. 해당 App 선택\n" \
                   f"3. 'OAuth & Permissions' → 'Scopes' 섹션에서 권한 추가:\n" \
                   f"   - channels:read (채널 목록 조회)\n" \
                   f"   - groups:read (비공개 채널 목록 조회)\n" \
                   f"4. 🔴 'Reinstall to Workspace' 버튼 클릭 (필수!)\n" \
                   f"5. 새로 발급된 토큰으로 .env 파일 업데이트\n" \
                   f"6. Streamlit 앱 재시작\n\n" \
                   f"현재 부족한 권한: {needed}"
        elif error_code == 'invalid_auth':
            return "❌ Slack Bot Token이 유효하지 않습니다.\n" \
                   f"💡 새 토큰으로 .env 파일을 업데이트했나요?"
        else:
            return f"❌ Slack API 오류: {error_code}\n상세: {e.response}"
    except Exception as e:
        return f"❌ Slack 채널 목록 조회 중 오류: {str(e)}"


@tool
def slack_get_channel_messages(channel: str, limit: int = 50) -> str:
    """Slack 채널의 최근 메시지를 조회합니다.
    
    Args:
        channel: 채널 이름 (예: 'backend', '#backend') 또는 채널 ID
        limit: 조회할 메시지 수 (기본값: 50)
    
    Returns:
        메시지 목록
    """
    try:
        slack_token = os.getenv("SLACK_BOT_TOKEN")
        if not slack_token:
            return "❌ SLACK_BOT_TOKEN이 설정되지 않았습니다."
        
        client = WebClient(token=slack_token)
        
        # 채널 이름에서 # 제거
        channel_name = channel.lstrip('#')
        
        # 채널 ID 찾기
        channels_response = client.conversations_list(types="public_channel,private_channel")
        channel_id = None
        
        for ch in channels_response["channels"]:
            if ch["name"] == channel_name or ch["id"] == channel:
                channel_id = ch["id"]
                break
        
        if not channel_id:
            return f"❌ '{channel}' 채널을 찾을 수 없습니다."
        
        # 메시지 조회
        response = client.conversations_history(channel=channel_id, limit=limit)
        
        if response["ok"]:
            messages = response["messages"]
            result = f"📬 Slack #{channel_name} 채널의 최근 {len(messages)}개 메시지:\n\n"
            
            for msg in reversed(messages[:20]):  # 최신순으로 20개만
                user_id = msg.get("user", "Unknown")
                text = msg.get("text", "")
                ts = msg.get("ts", "")
                
                # 사용자 이름 조회
                try:
                    user_info = client.users_info(user=user_id)
                    username = user_info["user"]["real_name"]
                except:
                    username = user_id
                
                result += f"• [{username}]: {text[:100]}\n"
            
            return result
        else:
            return f"❌ 메시지 조회 실패: {response}"
            
    except Exception as e:
        return f"❌ Slack 메시지 조회 중 오류: {str(e)}"


@tool
def slack_send_message(channel_id: str, message: str) -> str:
    """
    Slack 채널에 메시지를 전송합니다.
    
    Args:
        channel_id: Slack 채널 ID, 채널 이름, 또는 빈 문자열 (자동으로 기본 채널 선택)
        message: 전송할 메시지 내용
    
    Returns:
        전송 결과
    """
    try:
        client = get_slack_client()
        
        # 🔥 자동 채널 선택 또는 기본 채널 사용
        target_channel = channel_id.strip() if channel_id else ""
        
        logger.info(f"[Slack] 전송 요청 - 채널: '{target_channel}' (길이: {len(target_channel)})")
        
        # 빈 문자열인 경우 기본 채널 시도
        if not target_channel:
            logger.info("[Slack] 채널이 지정되지 않음, 기본 채널 검색 시작")
            default_channels = ["회의", "전체", "general", "랜덤", "random"]
            
            try:
                # 채널 목록 가져오기
                channels_response = client.conversations_list(
                    types="public_channel,private_channel",
                    limit=200  # 더 많은 채널 조회
                )
                all_channels = channels_response.get("channels", [])
                
                logger.info(f"[Slack] 총 {len(all_channels)}개 채널 조회됨")
                
                # 디버깅: 채널 목록 로깅 (처음 10개)
                for idx, ch in enumerate(all_channels[:10]):
                    logger.info(f"[Slack] 채널 {idx+1}: {ch.get('name')} (ID: {ch.get('id')})")
                
                # 기본 채널 검색 (우선순위 순서)
                for default_ch in default_channels:
                    default_ch_lower = default_ch.lower()
                    
                    for ch in all_channels:
                        ch_name = ch.get("name", "").lower()
                        
                        # 정확히 일치하는 경우
                        if ch_name == default_ch_lower:
                            target_channel = ch.get("id")
                            logger.info(f"[Slack] ✅ 기본 채널 발견 (정확 일치): {ch.get('name')} (ID: {target_channel})")
                            break
                        
                        # 부분 일치하는 경우 (예: "회의실" 채널이 "회의"로 검색됨)
                        if default_ch_lower in ch_name:
                            target_channel = ch.get("id")
                            logger.info(f"[Slack] ✅ 기본 채널 발견 (부분 일치): {ch.get('name')} (ID: {target_channel})")
                            break
                    
                    if target_channel:
                        break
                
                if not target_channel:
                    # 채널을 찾지 못한 경우, 첫 번째 공개 채널 사용
                    public_channels = [ch for ch in all_channels if ch.get("is_channel") and not ch.get("is_private")]
                    if public_channels:
                        target_channel = public_channels[0].get("id")
                        fallback_name = public_channels[0].get("name")
                        logger.warning(f"[Slack] ⚠️ 기본 채널을 찾지 못함, 첫 번째 공개 채널 사용: {fallback_name} (ID: {target_channel})")
                    else:
                        available_channels = [ch.get('name') for ch in all_channels[:10]]
                        return f"❌ Slack 기본 채널을 찾을 수 없습니다.\n\n시도한 채널: {', '.join(default_channels)}\n\n사용 가능한 채널 (최대 10개):\n" + "\n".join(f"  - {ch}" for ch in available_channels) + f"\n\n💡 slack_send_message(channel_id=\"채널이름\", message=\"...\")로 직접 지정하세요."
                    
            except SlackApiError as e:
                logger.error(f"[Slack] 채널 목록 조회 실패: {e.response['error']}")
                return f"❌ Slack 채널 목록 조회 실패: {e.response['error']}\n\n💡 채널 ID를 직접 지정해 보세요."
        
        # 채널 이름인 경우 ID로 변환 (C로 시작하지 않으면 이름으로 간주)
        elif not target_channel.startswith('C'):
            logger.info(f"[Slack] 채널 이름으로 ID 검색: {target_channel}")
            channel_id_result = get_channel_id(client, target_channel)
            
            if not channel_id_result:
                # 채널을 찾지 못한 경우, 유사한 이름 검색
                try:
                    channels_response = client.conversations_list(types="public_channel,private_channel", limit=100)
                    all_channels = channels_response.get("channels", [])
                    
                    # 부분 일치 검색
                    similar_channels = []
                    search_name = target_channel.lower()
                    for ch in all_channels:
                        ch_name = ch.get("name", "").lower()
                        if search_name in ch_name or ch_name in search_name:
                            similar_channels.append((ch.get("name"), ch.get("id")))
                    
                    if similar_channels:
                        # 가장 유사한 채널 사용
                        target_channel = similar_channels[0][1]
                        logger.info(f"[Slack] 유사한 채널 발견: {similar_channels[0][0]} (ID: {target_channel})")
                    else:
                        available = [ch.get('name') for ch in all_channels[:10]]
                        return f"❌ 채널을 찾을 수 없습니다: '{channel_id}'\n\n사용 가능한 채널 (최대 10개):\n" + "\n".join(f"  - {ch}" for ch in available)
                except:
                    return f"❌ 채널을 찾을 수 없습니다: {target_channel}\n\n💡 Tips:\n- 채널 이름을 정확히 입력하세요\n- 또는 빈 문자열(\"\")을 사용하여 기본 채널로 전송하세요"
            else:
                target_channel = channel_id_result
                logger.info(f"[Slack] 채널 ID 발견: {target_channel}")
        
        # 메시지 전송
        try:
            logger.info(f"[Slack] 메시지 전송 시도 (채널: {target_channel})")
            response = client.chat_postMessage(
                channel=target_channel,
                text=message
            )
            
            if response["ok"]:
                channel_info = response.get("channel", target_channel)
                
                # 채널 이름 조회
                try:
                    channel_details = client.conversations_info(channel=target_channel)
                    channel_name = channel_details["channel"]["name"]
                except:
                    channel_name = channel_info
                
                logger.info(f"[Slack] ✅ 메시지 전송 성공 (채널: {channel_name})")
                return f"✅ Slack 메시지 전송 완료\n채널: #{channel_name} (ID: {channel_info})\n메시지: {message[:100]}{'...' if len(message) > 100 else ''}"
            else:
                error = response.get('error', 'Unknown error')
                logger.error(f"[Slack] 메시지 전송 실패: {error}")
                return f"❌ Slack 메시지 전송 실패: {error}"
        
        except SlackApiError as e:
            error_code = e.response['error']
            logger.error(f"[Slack] API 오류 (채널: {target_channel}): {error_code}")
            
            if error_code == 'channel_not_found':
                return f"❌ 채널을 찾을 수 없습니다: {target_channel}\n\n💡 slack_list_channels 도구로 사용 가능한 채널을 확인하세요."
            elif error_code == 'not_in_channel':
                return f"❌ Bot이 채널에 추가되지 않았습니다.\n\n해당 채널에서 다음 명령 실행:\n  `/invite @your_bot_name`"
            elif error_code == 'missing_scope':
                needed = e.response.get('needed', 'chat:write')
                return f"❌ Slack Bot 권한 부족: '{needed}' 권한 필요\n\nhttps://api.slack.com/apps 에서 권한 추가 후 재설치 필요"
            else:
                return f"❌ Slack API 오류: {error_code}\n\n상세: {e.response}"
    
    except ValueError as e:
        logger.error(f"[Slack] 설정 오류: {str(e)}")
        return f"❌ {str(e)}"
    except Exception as e:
        logger.error(f"[Slack] 예상치 못한 오류: {str(e)}", exc_info=True)
        return f"❌ Slack 메시지 전송 실패: {str(e)}\n\n로그를 확인하세요."
