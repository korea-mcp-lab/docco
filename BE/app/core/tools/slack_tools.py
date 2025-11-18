"""
Slack Tools - config 기반 토큰 관리
"""
from typing import Optional
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from app.models.tokens import TokenSource


def get_slack_client(config: RunnableConfig) -> WebClient:
    """config에서 Slack 토큰을 가져와 WebClient 생성"""
    api_tokens = config.get("configurable", {}).get("api_tokens", {})
    slack_token = api_tokens.get(TokenSource.SLACK)
    
    if not slack_token:
        raise ValueError("Slack 토큰이 설정되지 않았습니다.")
    
    return WebClient(token=slack_token)


def get_channel_id(client: WebClient, channel_name: str) -> Optional[str]:
    """채널 이름으로 채널 ID 찾기"""
    try:
        channel_name = channel_name.lstrip('#')
        result = client.conversations_list(types="public_channel,private_channel")
        
        for channel in result["channels"]:
            if channel["name"] == channel_name:
                return channel["id"]
        
        return None
    except Exception:
        return None


@tool
def slack_send_message(channel_id: str, message: str, config: RunnableConfig) -> str:
    """
    Slack 채널에 메시지를 전송합니다.
    
    Args:
        channel_id: Slack 채널 ID, 채널 이름, 또는 빈 문자열 (자동으로 기본 채널 선택)
        message: 전송할 메시지 내용
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        전송 결과
    """
    try:
        client = get_slack_client(config)
        
        target_channel = channel_id.strip() if channel_id else ""
        
        # 빈 문자열인 경우 기본 채널 검색
        if not target_channel:
            default_channels = ["회의", "전체", "general", "랜덤", "random"]
            
            try:
                channels_response = client.conversations_list(
                    types="public_channel,private_channel",
                    limit=200
                )
                all_channels = channels_response.get("channels", [])
                
                for default_ch in default_channels:
                    default_ch_lower = default_ch.lower()
                    
                    for ch in all_channels:
                        ch_name = ch.get("name", "").lower()
                        
                        if ch_name == default_ch_lower or default_ch_lower in ch_name:
                            target_channel = ch.get("id")
                            break
                    
                    if target_channel:
                        break
                
                if not target_channel:
                    public_channels = [ch for ch in all_channels if ch.get("is_channel") and not ch.get("is_private")]
                    if public_channels:
                        target_channel = public_channels[0].get("id")
                    else:
                        return "❌ Slack 기본 채널을 찾을 수 없습니다."
                    
            except SlackApiError as e:
                return f"❌ Slack 채널 목록 조회 실패: {e.response['error']}"
        
        # 채널 이름인 경우 ID로 변환
        elif not target_channel.startswith('C'):
            channel_id_result = get_channel_id(client, target_channel)
            
            if not channel_id_result:
                try:
                    channels_response = client.conversations_list(types="public_channel,private_channel", limit=100)
                    all_channels = channels_response.get("channels", [])
                    
                    similar_channels = []
                    search_name = target_channel.lower()
                    for ch in all_channels:
                        ch_name = ch.get("name", "").lower()
                        if search_name in ch_name or ch_name in search_name:
                            similar_channels.append((ch.get("name"), ch.get("id")))
                    
                    if similar_channels:
                        target_channel = similar_channels[0][1]
                    else:
                        available = [ch.get('name') for ch in all_channels[:10]]
                        return f"❌ 채널을 찾을 수 없습니다: '{channel_id}'\n\n사용 가능한 채널:\n" + "\n".join(f"  - {ch}" for ch in available)
                except:
                    return f"❌ 채널을 찾을 수 없습니다: {target_channel}"
            else:
                target_channel = channel_id_result
        
        # 메시지 전송
        try:
            response = client.chat_postMessage(
                channel=target_channel,
                text=message
            )
            
            if response["ok"]:
                channel_info = response.get("channel", target_channel)
                
                try:
                    channel_details = client.conversations_info(channel=target_channel)
                    channel_name = channel_details["channel"]["name"]
                except:
                    channel_name = channel_info
                
                return f"✅ Slack 메시지 전송 완료\n채널: #{channel_name} (ID: {channel_info})\n메시지: {message[:100]}{'...' if len(message) > 100 else ''}"
            else:
                error = response.get('error', 'Unknown error')
                return f"❌ Slack 메시지 전송 실패: {error}"
        
        except SlackApiError as e:
            error_code = e.response['error']
            
            if error_code == 'channel_not_found':
                return f"❌ 채널을 찾을 수 없습니다: {target_channel}"
            elif error_code == 'not_in_channel':
                return f"❌ Bot이 채널에 추가되지 않았습니다.\n\n해당 채널에서 다음 명령 실행:\n  `/invite @your_bot_name`"
            elif error_code == 'missing_scope':
                needed = e.response.get('needed', 'chat:write')
                return f"❌ Slack Bot 권한 부족: '{needed}' 권한 필요"
            else:
                return f"❌ Slack API 오류: {error_code}"
    
    except ValueError as e:
        return f"❌ {str(e)}"
    except Exception as e:
        return f"❌ Slack 메시지 전송 실패: {str(e)}"


@tool
def slack_list_channels(config: RunnableConfig) -> str:
    """Slack 워크스페이스의 채널 목록을 조회합니다."""
    try:
        client = get_slack_client(config)
        
        result = client.conversations_list(types="public_channel,private_channel")
        
        channels = result["channels"]
        
        if not channels:
            return "📂 채널이 없습니다."
        
        channel_list = "📂 채널 목록:\n\n"
        
        for channel in channels:
            channel_list += f"• {channel['name']} (ID: {channel['id']})\n"
        
        return channel_list
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except Exception as e:
        return f"❌ Slack 채널 목록 조회 중 오류: {str(e)}"


@tool
def slack_get_channel_messages(channel: str, limit: int, config: RunnableConfig) -> str:
    """Slack 채널의 최근 메시지를 조회합니다.
    
    Args:
        channel: 채널 이름 (예: 'backend', '#backend') 또는 채널 ID
        limit: 조회할 메시지 수 (기본값: 50)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        메시지 목록
    """
    try:
        client = get_slack_client(config)
        
        channel_name = channel.lstrip('#')
        
        channels_response = client.conversations_list(types="public_channel,private_channel")
        channel_id = None
        
        for ch in channels_response["channels"]:
            if ch["name"] == channel_name or ch["id"] == channel:
                channel_id = ch["id"]
                break
        
        if not channel_id:
            return f"❌ '{channel}' 채널을 찾을 수 없습니다."
        
        response = client.conversations_history(channel=channel_id, limit=limit)
        
        if response["ok"]:
            messages = response["messages"]
            result = f"📬 Slack #{channel_name} 채널의 최근 {len(messages)}개 메시지:\n\n"
            
            for msg in reversed(messages[:20]):
                user_id = msg.get("user", "Unknown")
                text = msg.get("text", "")
                
                try:
                    user_info = client.users_info(user=user_id)
                    username = user_info["user"]["real_name"]
                except:
                    username = user_id
                
                result += f"• [{username}]: {text[:100]}\n"
            
            return result
        else:
            return f"❌ 메시지 조회 실패: {response}"
            
    except ValueError as e:
        return f"❌ {str(e)}"
    except Exception as e:
        return f"❌ Slack 메시지 조회 중 오류: {str(e)}"
