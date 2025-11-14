"""
Mattermost Tools - Mattermost REST API를 활용한 채널 데이터 읽기 및 메시지 전송
"""
import os
from typing import Optional, List, Dict, Any
import httpx
from dotenv import load_dotenv
from langchain_core.tools import tool
import logging

load_dotenv()

logger = logging.getLogger(__name__)


def get_mattermost_config() -> tuple[str, str]:
    """Mattermost 설정 정보 반환"""
    api_url = os.getenv("MATTERMOST_API_URL")
    token = os.getenv("MATTERMOST_BOT_TOKEN") or os.getenv("MATTERMOST_TOKEN")
    
    # API_URL이 없으면 기본 URL 구성
    if not api_url:
        base_url = os.getenv("MATTERMOST_URL")
        if base_url:
            # URL 정규화
            base_url = base_url.rstrip('/')
            api_url = f"{base_url}/api/v4"
        else:
            raise ValueError("MATTERMOST_URL 또는 MATTERMOST_API_URL이 설정되지 않았습니다.")
    
    if not token:
        raise ValueError("MATTERMOST_BOT_TOKEN 또는 MATTERMOST_TOKEN이 설정되지 않았습니다.")
    
    return api_url, token


def get_http_client() -> httpx.Client:
    """동기 HTTP 클라이언트 생성"""
    api_url, token = get_mattermost_config()
    
    return httpx.Client(
        base_url=api_url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        },
        timeout=30.0,
        verify=True
    )


def get_channel_info(client: httpx.Client, channel_identifier: str) -> tuple[Optional[dict], str]:
    """
    채널 정보를 가져옵니다. ID, 이름(name), 표시 이름(display_name)으로 조회를 시도합니다.
    
    Returns:
        (channel_dict, error_message) 튜플
    """
    # 먼저 채널 ID로 시도
    try:
        response = client.get(f"/channels/{channel_identifier}")
        response.raise_for_status()
        return response.json(), ""
    except httpx.HTTPStatusError as e:
        if e.response.status_code != 400 and e.response.status_code != 404:
            return None, f"채널 ID 조회 실패: {e.response.status_code} - {e.response.text}"
    
    # 채널 ID로 실패하면, 사용자의 모든 채널에서 이름으로 검색
    try:
        # 현재 사용자의 모든 채널 가져오기
        user_response = client.get("/users/me")
        user_response.raise_for_status()
        user = user_response.json()
        user_id = user.get('id')
        
        # 사용자가 속한 모든 채널 가져오기
        channels_response = client.get(f"/users/{user_id}/channels")
        channels_response.raise_for_status()
        channels = channels_response.json()
        
        # 채널 이름 또는 표시 이름으로 검색 (대소문자 구분 없이)
        search_name = channel_identifier.lower().strip()
        
        for channel in channels:
            # name 필드 체크 (예: "meeting")
            channel_name = channel.get('name', '').lower()
            # display_name 필드 체크 (예: "회의")
            display_name = channel.get('display_name', '').lower()
            
            if search_name == channel_name or search_name == display_name:
                return channel, ""
        
        # 정확히 매칭되지 않으면 부분 일치 시도
        for channel in channels:
            channel_name = channel.get('name', '').lower()
            display_name = channel.get('display_name', '').lower()
            
            if search_name in channel_name or search_name in display_name:
                return channel, ""
        
        # 찾을 수 없으면 사용 가능한 채널 목록 제공
        available_channels = [f"{ch.get('display_name')} (name: {ch.get('name')})" for ch in channels[:10]]
        channels_list = "\n".join(available_channels)
        
        return None, f"채널을 찾을 수 없습니다: '{channel_identifier}'\n\n사용 가능한 채널 (최대 10개):\n{channels_list}"
    
    except Exception as e:
        return None, f"채널 조회 중 오류 발생: {str(e)}"


@tool
def mattermost_read_channel(channel_id: str, limit: int = 50) -> str:
    """
    Mattermost 채널의 최근 메시지를 읽습니다.
    
    Args:
        channel_id: Mattermost 채널 ID 또는 채널 이름/표시 이름 (예: "회의" 또는 "meeting" 또는 "d9ca5af507cfff4dea09feacab531908")
        limit: 가져올 메시지 수 (기본값: 50)
    
    Returns:
        채널 메시지 목록
    """
    try:
        with get_http_client() as client:
            # 채널 정보 가져오기 (ID 또는 이름으로)
            channel, error = get_channel_info(client, channel_id)
            if not channel:
                return f"❌ 채널 정보 조회 실패: {error}"
            
            channel_name = channel.get('display_name', 'Unknown')
            actual_channel_id = channel.get('id')
            
            # 채널 메시지 가져오기 (페이지네이션)
            all_posts = []
            page = 0
            per_page = min(limit, 60)
            
            try:
                while len(all_posts) < limit:
                    params = {"page": page, "per_page": per_page}
                    response = client.get(f"/channels/{actual_channel_id}/posts", params=params)
                    response.raise_for_status()
                    
                    data = response.json()
                    post_map = data.get("posts", {})
                    post_order = data.get("order", [])
                    
                    if not post_order:
                        break
                    
                    page_posts = [post_map[post_id] for post_id in post_order if post_id in post_map]
                    all_posts.extend(page_posts)
                    
                    if len(post_order) < per_page:
                        break
                    
                    page += 1
                    
            except httpx.HTTPStatusError as e:
                return f"❌ 채널 메시지 조회 실패: {e.response.status_code} - {e.response.text}"
            except Exception as e:
                return f"❌ 채널 메시지 조회 실패: {str(e)}"
            
            if not all_posts:
                return f"📭 Mattermost 채널 '{channel_name}'에 메시지가 없습니다."
            
            # 시간순 정렬 (oldest first)
            all_posts.reverse()
            
            messages = []
            post_count = 0
            
            # 사용자 정보 캐시
            user_cache = {}
            
            for post in all_posts:
                # 시스템 메시지 제외
                if post.get('type', '').startswith('system_'):
                    continue
                
                message_text = post.get('message', '').strip()
                if not message_text:
                    continue
                
                user_id = post.get('user_id')
                
                # 사용자 정보 가져오기 (캐시 사용)
                if user_id not in user_cache:
                    try:
                        user_response = client.get(f"/users/{user_id}")
                        user_response.raise_for_status()
                        user = user_response.json()
                        user_cache[user_id] = user.get('username', 'Unknown')
                    except:
                        user_cache[user_id] = 'Unknown'
                
                author = user_cache[user_id]
                
                # 메시지 길이 제한
                display_message = message_text[:200] + '...' if len(message_text) > 200 else message_text
                messages.append(f"• [{author}]: {display_message}")
                post_count += 1
                
                if post_count >= 20:
                    break
            
            if not messages:
                return f"📭 Mattermost 채널 '{channel_name}'에 일반 메시지가 없습니다."
            
            message_summary = "\n".join(messages)
            return f"💬 Mattermost 채널 '{channel_name}' 메시지 (전체: {len(all_posts)}개, 표시: {post_count}개):\n\n{message_summary}"
        
    except Exception as e:
        return f"❌ Mattermost 채널 읽기 실패: {str(e)}"


@tool
def mattermost_send_message(channel_id: str, message: str) -> str:
    """
    Mattermost 채널에 메시지를 전송합니다.
    
    Args:
        channel_id: Mattermost 채널 ID, 채널 이름/표시 이름, 또는 빈 문자열 (자동으로 기본 채널 선택)
        message: 전송할 메시지 내용
    
    Returns:
        전송 결과
    """
    try:
        with get_http_client() as client:
            # 🔥 자동 채널 선택 또는 기본 채널 사용
            target_channel_id = channel_id.strip() if channel_id else ""
            
            logger.info(f"[Mattermost] 전송 요청 - 채널: '{target_channel_id}' (길이: {len(target_channel_id)})")
            
            # 빈 문자열인 경우 기본 채널 시도
            if not target_channel_id:
                logger.info("[Mattermost] 채널이 지정되지 않음, 기본 채널 검색 시작")
                default_channels = ["회의", "전체", "town-square", "off-topic", "general"]
                
                # 사용자의 모든 채널 가져오기
                try:
                    user_response = client.get("/users/me")
                    user_response.raise_for_status()
                    user_id = user_response.json().get('id')
                    
                    channels_response = client.get(f"/users/{user_id}/channels")
                    channels_response.raise_for_status()
                    channels = channels_response.json()
                    
                    logger.info(f"[Mattermost] 총 {len(channels)}개 채널 조회됨")
                    
                    # 디버깅: 채널 목록 로깅 (처음 10개)
                    for idx, ch in enumerate(channels[:10]):
                        logger.info(f"[Mattermost] 채널 {idx+1}: {ch.get('display_name')} (name: {ch.get('name')}, ID: {ch.get('id')})")
                    
                    # 기본 채널 검색 (우선순위 순서)
                    for default_ch in default_channels:
                        default_ch_lower = default_ch.lower()
                        
                        for ch in channels:
                            ch_name = ch.get('name', '').lower()
                            ch_display = ch.get('display_name', '').lower()
                            
                            # 정확히 일치하는 경우 (name 또는 display_name)
                            if ch_name == default_ch_lower or ch_display == default_ch_lower:
                                target_channel_id = ch.get('id')
                                logger.info(f"[Mattermost] ✅ 기본 채널 발견 (정확 일치): {ch.get('display_name')} (ID: {target_channel_id})")
                                break
                            
                            # 부분 일치하는 경우
                            if default_ch_lower in ch_name or default_ch_lower in ch_display:
                                target_channel_id = ch.get('id')
                                logger.info(f"[Mattermost] ✅ 기본 채널 발견 (부분 일치): {ch.get('display_name')} (ID: {target_channel_id})")
                                break
                        
                        if target_channel_id:
                            break
                    
                    if not target_channel_id:
                        # 채널을 찾지 못한 경우, 첫 번째 공개 채널 사용
                        public_channels = [ch for ch in channels if ch.get('type') == 'O']  # 'O' = Open/Public
                        if public_channels:
                            target_channel_id = public_channels[0].get('id')
                            fallback_name = public_channels[0].get('display_name')
                            logger.warning(f"[Mattermost] ⚠️ 기본 채널을 찾지 못함, 첫 번째 공개 채널 사용: {fallback_name} (ID: {target_channel_id})")
                        else:
                            available_channels = [f"{ch.get('display_name')} (name: {ch.get('name')})" for ch in channels[:10]]
                            return f"❌ Mattermost 기본 채널을 찾을 수 없습니다.\n\n시도한 채널: {', '.join(default_channels)}\n\n사용 가능한 채널 (최대 10개):\n" + "\n".join(f"  - {ch}" for ch in available_channels) + f"\n\n💡 mattermost_send_message(channel_id=\"채널이름\", message=\"...\")로 직접 지정하세요."
                
                except Exception as e:
                    logger.error(f"[Mattermost] 기본 채널 검색 실패: {str(e)}")
                    return f"❌ Mattermost 기본 채널 검색 실패: {str(e)}\n\n💡 채널 ID를 직접 지정해 보세요."
            else:
                # 채널 정보 가져오기 (ID, name, display_name 모두 지원)
                channel, error = get_channel_info(client, target_channel_id)
                if not channel:
                    return f"❌ 채널 정보 조회 실패: {error}"
                
                target_channel_id = channel.get('id')
            
            # 최종 채널 정보 확인
            try:
                ch_response = client.get(f"/channels/{target_channel_id}")
                ch_response.raise_for_status()
                channel_info = ch_response.json()
                channel_name = channel_info.get('display_name', 'Unknown')
            except:
                channel_name = target_channel_id
            
            # 메시지 전송
            try:
                logger.info(f"[Mattermost] 메시지 전송 시도 (채널: {target_channel_id})")
                payload = {
                    'channel_id': target_channel_id,
                    'message': message
                }
                response = client.post("/posts", json=payload)
                response.raise_for_status()
                post = response.json()
                post_id = post.get('id', 'Unknown')
                
                logger.info(f"[Mattermost] ✅ 메시지 전송 성공 (채널: {channel_name})")
                return f"✅ Mattermost 메시지 전송 완료\n채널: {channel_name}\n메시지 ID: {post_id}\n전송 내용: {message[:100]}{'...' if len(message) > 100 else ''}"
            except httpx.HTTPStatusError as e:
                logger.error(f"[Mattermost] API 오류 (채널: {channel_name}): {e.response.status_code}")
                return f"❌ 메시지 전송 실패 (채널: {channel_name}): {e.response.status_code} - {e.response.text}"
        
    except Exception as e:
        logger.error(f"[Mattermost] 예상치 못한 오류: {str(e)}", exc_info=True)
        return f"❌ Mattermost 메시지 전송 실패: {str(e)}\n\n로그를 확인하세요."


@tool
def mattermost_list_channels(team_id: Optional[str] = None) -> str:
    """
    Mattermost 팀의 채널 목록을 조회합니다.
    
    Args:
        team_id: 팀 ID (선택사항, 없으면 사용자가 속한 모든 채널)
    
    Returns:
        채널 목록
    """
    try:
        with get_http_client() as client:
            # 현재 사용자 정보
            try:
                response = client.get("/users/me")
                response.raise_for_status()
                user = response.json()
                user_id = user.get('id')
            except httpx.HTTPStatusError as e:
                return f"❌ 사용자 정보 조회 실패: {e.response.status_code}"
            
            # 채널 목록 가져오기
            try:
                if team_id:
                    response = client.get(f"/users/{user_id}/teams/{team_id}/channels")
                else:
                    response = client.get(f"/users/{user_id}/channels")
                response.raise_for_status()
                channels = response.json()
            except httpx.HTTPStatusError as e:
                return f"❌ 채널 목록 조회 실패: {e.response.status_code}"
            
            if not channels:
                return "📁 접근 가능한 Mattermost 채널이 없습니다."
            
            result = f"📁 Mattermost 채널 목록 (총 {len(channels)}개):\n\n"
            for idx, ch in enumerate(channels[:20], 1):
                ch_name = ch.get('display_name', 'Unknown')
                ch_id = ch.get('id', 'Unknown')
                ch_type = ch.get('type', 'Unknown')
                result += f"{idx}. {ch_name}\n   ID: {ch_id}\n   Type: {ch_type}\n\n"
            
            if len(channels) > 20:
                result += f"... 외 {len(channels) - 20}개 채널\n"
            
            return result
        
    except Exception as e:
        return f"❌ Mattermost 채널 목록 조회 실패: {str(e)}"
