"""
Mattermost Tools - config 기반 토큰 관리
"""
from typing import Optional
import httpx
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from app.models.tokens import TokenSource
from app.core.config import settings


def get_mattermost_client(config: RunnableConfig) -> httpx.Client:
    """config에서 Mattermost 토큰을 가져와 HTTP 클라이언트 생성"""
    api_tokens = config.get("configurable", {}).get("api_tokens", {})
    mm_token = api_tokens.get(TokenSource.MATTERMOST)
    
    if not mm_token:
        raise ValueError("Mattermost 토큰이 설정되지 않았습니다.")
    
    # Mattermost API URL (환경변수 또는 기본값)
    api_url = settings.MATTERMOST_API_URL if hasattr(settings, 'MATTERMOST_API_URL') else "https://meeting.ssafy.com/api/v4"
    
    return httpx.Client(
        base_url=api_url,
        headers={
            "Authorization": f"Bearer {mm_token}",
            "Content-Type": "application/json"
        },
        timeout=30.0,
        verify=True
    )


@tool
def mattermost_send_message(channel_id: str, message: str, config: RunnableConfig) -> str:
    """
    Mattermost 채널에 메시지를 전송합니다.
    
    Args:
        channel_id: Mattermost 채널 ID, 채널 이름, 또는 빈 문자열
        message: 전송할 메시지
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        전송 결과
    """
    try:
        client = get_mattermost_client(config)
        
        target_channel = channel_id.strip() if channel_id else ""
        
        # 빈 문자열인 경우 기본 채널 검색
        if not target_channel:
            try:
                user_response = client.get("/users/me")
                user_response.raise_for_status()
                user = user_response.json()
                user_id = user.get('id')
                
                channels_response = client.get(f"/users/{user_id}/channels")
                channels_response.raise_for_status()
                channels = channels_response.json()
                
                default_channels = ["회의", "전체", "town-square", "off-topic", "general"]
                
                for default_ch in default_channels:
                    search_name = default_ch.lower()
                    
                    for channel in channels:
                        ch_name = channel.get('name', '').lower()
                        display_name = channel.get('display_name', '').lower()
                        
                        if search_name == ch_name or search_name == display_name or search_name in display_name:
                            target_channel = channel.get('id')
                            break
                    
                    if target_channel:
                        break
                
                if not target_channel and channels:
                    target_channel = channels[0].get('id')
                
                if not target_channel:
                    return "❌ Mattermost 기본 채널을 찾을 수 없습니다."
                    
            except httpx.HTTPStatusError as e:
                return f"❌ Mattermost 채널 목록 조회 실패: {e.response.status_code}"
        
        # 채널 이름인 경우 ID로 변환
        elif len(target_channel) < 26:  # Mattermost ID는 26자
            try:
                user_response = client.get("/users/me")
                user_response.raise_for_status()
                user = user_response.json()
                user_id = user.get('id')
                
                channels_response = client.get(f"/users/{user_id}/channels")
                channels_response.raise_for_status()
                channels = channels_response.json()
                
                search_name = target_channel.lower()
                
                for channel in channels:
                    ch_name = channel.get('name', '').lower()
                    display_name = channel.get('display_name', '').lower()
                    
                    if search_name == ch_name or search_name == display_name:
                        target_channel = channel.get('id')
                        break
                
                if len(target_channel) < 26:
                    return f"❌ 채널을 찾을 수 없습니다: {channel_id}"
                    
            except httpx.HTTPStatusError:
                return f"❌ 채널 정보를 찾을 수 없습니다: {target_channel}"
        
        # 메시지 전송
        try:
            response = client.post(
                "/posts",
                json={
                    "channel_id": target_channel,
                    "message": message
                }
            )
            response.raise_for_status()
            post = response.json()
            
            try:
                channel_response = client.get(f"/channels/{target_channel}")
                channel_info = channel_response.json()
                channel_name = channel_info.get('display_name') or channel_info.get('name')
            except:
                channel_name = target_channel
            
            return f"✅ Mattermost 메시지 전송 완료\n채널: {channel_name}\n메시지: {message[:100]}{'...' if len(message) > 100 else ''}"
            
        except httpx.HTTPStatusError as e:
            return f"❌ Mattermost 메시지 전송 실패: {e.response.status_code} - {e.response.text}"
    
    except ValueError as e:
        return f"❌ {str(e)}"
    except Exception as e:
        return f"❌ Mattermost 메시지 전송 중 오류: {str(e)}"


@tool
def mattermost_read_channel(channel_id: str, limit: int, config: RunnableConfig) -> str:
    """Mattermost 채널의 최근 메시지를 조회합니다.
    
    Args:
        channel_id: 채널 ID 또는 이름
        limit: 조회할 메시지 수
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        메시지 목록
    """
    try:
        client = get_mattermost_client(config)
        
        target_channel = channel_id
        
        # 채널 이름인 경우 ID로 변환
        if len(target_channel) < 26:
            try:
                user_response = client.get("/users/me")
                user_response.raise_for_status()
                user = user_response.json()
                user_id = user.get('id')
                
                channels_response = client.get(f"/users/{user_id}/channels")
                channels_response.raise_for_status()
                channels = channels_response.json()
                
                search_name = target_channel.lower()
                
                for channel in channels:
                    ch_name = channel.get('name', '').lower()
                    display_name = channel.get('display_name', '').lower()
                    
                    if search_name == ch_name or search_name == display_name:
                        target_channel = channel.get('id')
                        break
                        
            except httpx.HTTPStatusError:
                return f"❌ 채널을 찾을 수 없습니다: {channel_id}"
        
        # 메시지 조회
        response = client.get(f"/channels/{target_channel}/posts", params={"per_page": limit})
        response.raise_for_status()
        posts_data = response.json()
        
        posts = posts_data.get("posts", {})
        order = posts_data.get("order", [])
        
        if not posts:
            return "🔍 메시지가 없습니다."
        
        result = f"📬 Mattermost 채널 메시지 ({len(order)}개):\n\n"
        
        for post_id in reversed(order[:20]):
            post = posts.get(post_id, {})
            user_id = post.get("user_id", "Unknown")
            message = post.get("message", "")
            
            try:
                user_response = client.get(f"/users/{user_id}")
                user_info = user_response.json()
                username = user_info.get("username", user_id)
            except:
                username = user_id
            
            result += f"• [{username}]: {message[:100]}\n"
        
        return result
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except httpx.HTTPStatusError as e:
        return f"❌ Mattermost API 오류: {e.response.status_code}"
    except Exception as e:
        return f"❌ Mattermost 메시지 조회 중 오류: {str(e)}"


@tool
def mattermost_list_channels(config: RunnableConfig) -> str:
    """Mattermost의 채널 목록을 조회합니다."""
    try:
        client = get_mattermost_client(config)
        
        user_response = client.get("/users/me")
        user_response.raise_for_status()
        user = user_response.json()
        user_id = user.get('id')
        
        channels_response = client.get(f"/users/{user_id}/channels")
        channels_response.raise_for_status()
        channels = channels_response.json()
        
        if not channels:
            return "📂 채널이 없습니다."
        
        result = "📂 Mattermost 채널 목록:\n\n"
        
        for channel in channels:
            name = channel.get('display_name') or channel.get('name')
            ch_id = channel.get('id')
            result += f"• {name} (ID: {ch_id})\n"
        
        return result
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except httpx.HTTPStatusError as e:
        return f"❌ Mattermost API 오류: {e.response.status_code}"
    except Exception as e:
        return f"❌ Mattermost 채널 목록 조회 중 오류: {str(e)}"
