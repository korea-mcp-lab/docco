"""
Notion Search Tools - Notion SDK를 활용한 페이지 검색 도구
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from notion_client import Client
from dotenv import load_dotenv

load_dotenv()

# 사용자 정보 캐시
USER_CACHE = {}


def get_notion_client() -> Client:
    """Notion 클라이언트 초기화"""
    notion_token = os.getenv("NOTION_API_KEY")
    if not notion_token:
        raise ValueError("NOTION_API_KEY가 설정되지 않았습니다.")
    return Client(auth=notion_token)


def get_user_info(notion: Client, user_id: str) -> Optional[Dict[str, Any]]:
    """사용자 정보 가져오기 (캐싱 적용)"""
    if not user_id:
        return None
    
    # 캐시에 있으면 반환
    if user_id in USER_CACHE:
        return USER_CACHE[user_id]
    
    try:
        user_data = notion.users.retrieve(user_id)
        user_info = {
            'id': user_data.get('id'),
            'name': user_data.get('name'),
            'avatar_url': user_data.get('avatar_url'),
            'type': user_data.get('type'),  # 'person' or 'bot'
            'email': user_data.get('person', {}).get('email') if user_data.get('type') == 'person' else None
        }
        USER_CACHE[user_id] = user_info
        return user_info
    except Exception as e:
        print(f"⚠️ 사용자 정보 가져오기 실패 ({user_id[:8]}...): {e}")
        return None


def extract_title(page: Dict[str, Any]) -> str:
    """페이지에서 제목 추출"""
    try:
        properties = page.get("properties", {})
        
        # 다양한 제목 속성 시도
        for key in ["Name", "Title", "title", "name", "이름"]:
            if key in properties:
                title_prop = properties[key]
                if title_prop.get("type") == "title" and title_prop.get("title"):
                    return "".join([t.get("plain_text", "") for t in title_prop["title"]])
        
        # 제목이 없으면 URL의 일부 반환
        return page.get("url", "").split("/")[-1][:8] or "Untitled"
        
    except Exception:
        return "Untitled"


def extract_icon(icon_obj: Optional[Dict]) -> Optional[str]:
    """아이콘 정보 추출"""
    if not icon_obj or not isinstance(icon_obj, dict):
        return None
    
    icon_type = icon_obj.get('type')
    if icon_type == 'emoji':
        return icon_obj.get('emoji')
    elif icon_type == 'external':
        return icon_obj.get('external', {}).get('url')
    elif icon_type == 'file':
        return icon_obj.get('file', {}).get('url')
    return None


def extract_cover(cover_obj: Optional[Dict]) -> Optional[str]:
    """커버 이미지 정보 추출"""
    if not cover_obj or not isinstance(cover_obj, dict):
        return None
    
    cover_type = cover_obj.get('type')
    if cover_type == 'external':
        return cover_obj.get('external', {}).get('url')
    elif cover_type == 'file':
        return cover_obj.get('file', {}).get('url')
    return None


def extract_parent_info(parent_obj: Optional[Dict]) -> tuple:
    """부모 정보 추출"""
    if not parent_obj or not isinstance(parent_obj, dict):
        return None, None
    
    parent_type = parent_obj.get('type')
    parent_id = parent_obj.get(parent_type) if parent_type else None
    return parent_type, parent_id


def extract_text_from_block(block: Dict[str, Any]) -> str:
    """블록에서 텍스트 추출"""
    block_type = block.get("type", "")
    
    if not block_type:
        return ""
    
    block_content = block.get(block_type, {})
    
    # rich_text 필드에서 텍스트 추출
    if "rich_text" in block_content:
        texts = [rt.get("plain_text", "") for rt in block_content["rich_text"]]
        return "".join(texts)
    
    # 특수 블록 타입 처리
    if block_type == "child_page":
        return f"[하위 페이지: {block_content.get('title', 'Untitled')}]"
    elif block_type == "child_database":
        return f"[하위 데이터베이스: {block_content.get('title', 'Untitled')}]"
    elif block_type == "code":
        code_texts = [rt.get("plain_text", "") for rt in block_content.get("rich_text", [])]
        language = block_content.get("language", "plain text")
        return f"```{language}\n{''.join(code_texts)}\n```"
    
    return ""


def get_page_content(notion: Client, page_id: str) -> Optional[str]:
    """페이지의 실제 컨텐츠 가져오기 (블록 단위)"""
    try:
        blocks_response = notion.blocks.children.list(block_id=page_id, page_size=100)
        blocks = blocks_response.get("results", [])
        
        # 블록에서 텍스트 추출
        content_parts = []
        for block in blocks:
            text = extract_text_from_block(block)
            if text:
                content_parts.append(text)
            
            # 하위 블록이 있으면 재귀적으로 가져오기
            if block.get("has_children", False):
                try:
                    child_blocks = notion.blocks.children.list(block_id=block["id"])
                    for child_block in child_blocks.get("results", []):
                        child_text = extract_text_from_block(child_block)
                        if child_text:
                            content_parts.append(f"  {child_text}")  # 들여쓰기
                except Exception:
                    pass  # 하위 블록 가져오기 실패해도 계속 진행
        
        return "\n\n".join(content_parts) if content_parts else ""
        
    except Exception as e:
        print(f"  ⚠️ 페이지 {page_id} 컨텐츠 가져오기 실패: {e}")
        return ""


def parse_page_metadata(notion: Client, page: Dict[str, Any], include_content: bool = False) -> Dict[str, Any]:
    """페이지 메타데이터 파싱 (작성자 정보 포함, 선택적으로 페이지 내용 포함)"""
    parent_type, parent_id = extract_parent_info(page.get('parent'))
    
    # 작성자 정보 가져오기
    created_by_id = page.get('created_by', {}).get('id')
    last_edited_by_id = page.get('last_edited_by', {}).get('id')
    
    created_by_info = get_user_info(notion, created_by_id) if created_by_id else None
    last_edited_by_info = get_user_info(notion, last_edited_by_id) if last_edited_by_id else None
    
    metadata = {
        'id': page.get('id'),
        'object': page.get('object'),
        'title': extract_title(page),
        'created_time': page.get('created_time'),
        'last_edited_time': page.get('last_edited_time'),
        'created_by': {
            'id': created_by_id,
            'name': created_by_info.get('name') if created_by_info else 'Unknown',
            'email': created_by_info.get('email') if created_by_info else None,
            'type': created_by_info.get('type') if created_by_info else None
        },
        'last_edited_by': {
            'id': last_edited_by_id,
            'name': last_edited_by_info.get('name') if last_edited_by_info else 'Unknown',
            'email': last_edited_by_info.get('email') if last_edited_by_info else None,
            'type': last_edited_by_info.get('type') if last_edited_by_info else None
        },
        'url': page.get('url'),
        'public_url': page.get('public_url'),
        'archived': page.get('archived', False),
        'in_trash': page.get('in_trash', False),
        'parent_type': parent_type,
        'parent_id': parent_id,
        'icon': extract_icon(page.get('icon')),
        'cover': extract_cover(page.get('cover')),
    }
    
    # 페이지 내용 포함 옵션
    if include_content:
        content = get_page_content(notion, page.get('id'))
        metadata['content'] = content
        metadata['content_length'] = len(content) if content else 0
    
    return metadata


async def get_all_notion_pages(include_content: bool = False) -> Dict[str, Any]:
    """
    Tool 1: 전체 Notion 페이지 메타데이터를 가져오는 도구
    
    Args:
        include_content: 페이지 내용을 포함할지 여부 (기본값: False)
    
    Returns:
        Dict: {
            "success": bool,
            "pages": List[Dict],
            "total_count": int,
            "message": str
        }
    """
    try:
        notion = get_notion_client()
        all_pages = []
        
        # Notion Search API를 사용하여 모든 페이지 검색
        has_more = True
        start_cursor = None
        
        print(f"🔍 전체 페이지 메타데이터 수집 중{' (내용 포함)' if include_content else ''}...")
        
        while has_more:
            response = notion.search(
                filter={"property": "object", "value": "page"},
                sort={"direction": "descending", "timestamp": "last_edited_time"},
                start_cursor=start_cursor,
                page_size=100
            )
            
            results = response.get("results", [])
            all_pages.extend(results)
            
            has_more = response.get("has_more", False)
            start_cursor = response.get("next_cursor")
            
            print(f"  📄 {len(all_pages)}개 페이지 수집 중...")
        
        # 메타데이터 파싱
        formatted_pages = []
        for i, page in enumerate(all_pages, 1):
            if include_content and i % 10 == 0:
                print(f"  📝 {i}/{len(all_pages)} 페이지 내용 수집 중...")
            formatted_pages.append(parse_page_metadata(notion, page, include_content))
        
        print(f"✅ 총 {len(formatted_pages)}개 페이지 메타데이터 수집 완료")
        
        return {
            "success": True,
            "pages": formatted_pages,
            "total_count": len(formatted_pages),
            "message": f"총 {len(formatted_pages)}개의 페이지 메타데이터를 가져왔습니다."
        }
        
    except Exception as e:
        return {
            "success": False,
            "pages": [],
            "total_count": 0,
            "error": str(e),
            "message": f"페이지 메타데이터 조회 실패: {str(e)}"
        }


async def get_notion_pages_after_date(
    days_ago: Optional[int] = None,
    specific_date: Optional[str] = None,
    include_content: bool = False
) -> Dict[str, Any]:
    """
    Tool 2: 특정 날짜 이후의 Notion 페이지 메타데이터를 가져오는 도구
    
    Args:
        days_ago: 며칠 전부터 가져올지 (예: 7 = 일주일 전부터)
        specific_date: 특정 날짜 (ISO 형식: "2024-01-01" 또는 "2024-01-01T00:00:00")
        include_content: 페이지 내용을 포함할지 여부 (기본값: False)
    
    Returns:
        Dict: {
            "success": bool,
            "pages": List[Dict],
            "total_count": int,
            "filter_date": str,
            "message": str
        }
    """
    try:
        notion = get_notion_client()
        
        # 날짜 계산
        if specific_date:
            if 'T' not in specific_date:
                specific_date = f"{specific_date}T00:00:00"
            filter_date = datetime.fromisoformat(specific_date.replace("Z", "+00:00"))
        elif days_ago:
            filter_date = datetime.now(timezone.utc) - timedelta(days=days_ago)
        else:
            filter_date = datetime.now(timezone.utc) - timedelta(days=7)  # 기본값: 7일
        
        filter_date_iso = filter_date.isoformat()
        
        print(f"🔍 {filter_date.strftime('%Y-%m-%d')} 이후 페이지 메타데이터 수집 중{' (내용 포함)' if include_content else ''}...")
        
        # Notion Search API로 모든 페이지 가져오기
        all_pages = []
        has_more = True
        start_cursor = None
        
        while has_more:
            response = notion.search(
                filter={"property": "object", "value": "page"},
                sort={"direction": "descending", "timestamp": "last_edited_time"},
                start_cursor=start_cursor,
                page_size=100
            )
            
            results = response.get("results", [])
            
            # 날짜 필터링 (생성일 또는 수정일이 filter_date 이후)
            filtered_results = []
            for page in results:
                created_time = page.get("created_time", "")
                last_edited_time = page.get("last_edited_time", "")
                
                if created_time >= filter_date_iso or last_edited_time >= filter_date_iso:
                    filtered_results.append(page)
                elif last_edited_time < filter_date_iso:
                    # 모든 결과가 필터 날짜 이전이면 중단
                    has_more = False
                    break
            
            all_pages.extend(filtered_results)
            
            if has_more:
                has_more = response.get("has_more", False)
                start_cursor = response.get("next_cursor")
            
            print(f"  📄 {len(all_pages)}개 페이지 발견...")
        
        # 메타데이터 파싱
        formatted_pages = []
        for i, page in enumerate(all_pages, 1):
            if include_content and i % 10 == 0:
                print(f"  📝 {i}/{len(all_pages)} 페이지 내용 수집 중...")
            formatted_pages.append(parse_page_metadata(notion, page, include_content))
        
        print(f"✅ {len(formatted_pages)}개 페이지 메타데이터 수집 완료")
        
        return {
            "success": True,
            "pages": formatted_pages,
            "total_count": len(formatted_pages),
            "filter_date": filter_date.strftime("%Y-%m-%d %H:%M:%S"),
            "message": f"{filter_date.strftime('%Y-%m-%d')} 이후 {len(formatted_pages)}개의 페이지를 찾았습니다."
        }
        
    except Exception as e:
        return {
            "success": False,
            "pages": [],
            "total_count": 0,
            "error": str(e),
            "message": f"페이지 메타데이터 조회 실패: {str(e)}"
        }


async def get_recent_notion_pages(days: int = 7, include_content: bool = False) -> Dict[str, Any]:
    """
    Tool 3: 최근(기본 7일) 페이지 메타데이터를 가져오는 도구
    
    Args:
        days: 며칠 전까지의 데이터를 가져올지 (기본값: 7일)
        include_content: 페이지 내용을 포함할지 여부 (기본값: False)
    
    Returns:
        Dict: {
            "success": bool,
            "pages": List[Dict],
            "total_count": int,
            "date_range": str,
            "message": str
        }
    """
    try:
        # get_notion_pages_after_date를 재사용
        result = await get_notion_pages_after_date(days_ago=days, include_content=include_content)
        
        if result["success"]:
            result["date_range"] = f"최근 {days}일"
            result["message"] = f"최근 {days}일 동안 {result['total_count']}개의 페이지가 생성되거나 수정되었습니다."
        
        return result
        
    except Exception as e:
        return {
            "success": False,
            "pages": [],
            "total_count": 0,
            "error": str(e),
            "message": f"최근 페이지 조회 실패: {str(e)}"
        }


# ============================================================
# LangChain Tool 래퍼
# ============================================================
from langchain.tools import tool

@tool
async def search_all_notion_pages() -> str:
    """
    모든 Notion 페이지의 메타데이터를 검색합니다.
    페이지 제목, 생성일, 수정일, 작성자 정보를 포함합니다.
    
    Returns:
        전체 페이지 메타데이터 목록
    """
    result = await get_all_notion_pages()
    
    if result["success"]:
        pages_summary = "\n".join([
            f"- [{p['title']}]({p['url']})\n"
            f"  작성자: {p['created_by']['name']} | 생성: {p['created_time'][:10]} | 수정: {p['last_edited_time'][:10]}"
            for p in result["pages"][:15]  # 최대 15개만 표시
        ])
        
        if result["total_count"] > 15:
            pages_summary += f"\n\n... 외 {result['total_count'] - 15}개 페이지"
        
        return f"📊 {result['message']}\n\n{pages_summary}"
    else:
        return f"❌ {result['message']}"


@tool
async def search_notion_pages_by_date(date: str) -> str:
    """
    특정 날짜 이후에 생성되거나 수정된 Notion 페이지의 메타데이터를 검색합니다.
    
    Args:
        date: 검색 시작 날짜 (형식: "YYYY-MM-DD" 예: "2024-01-15")
    
    Returns:
        해당 날짜 이후의 페이지 메타데이터 목록
    """
    result = await get_notion_pages_after_date(specific_date=date)
    
    if result["success"]:
        pages_summary = "\n".join([
            f"- [{p['title']}]({p['url']})\n"
            f"  작성자: {p['created_by']['name']} | 수정: {p['last_edited_time'][:10]}"
            for p in result["pages"][:15]
        ])
        
        if result["total_count"] > 15:
            pages_summary += f"\n\n... 외 {result['total_count'] - 15}개 페이지"
        
        return f"📅 {result['message']}\n\n{pages_summary}"
    else:
        return f"❌ {result['message']}"


@tool
async def search_recent_notion_pages(days: int = 7) -> str:
    """
    최근 며칠 동안 생성되거나 수정된 Notion 페이지의 메타데이터를 검색합니다.
    
    Args:
        days: 며칠 전까지 검색할지 (기본값: 7일, 즉 일주일)
    
    Returns:
        최근 페이지 메타데이터 목록
    """
    result = await get_recent_notion_pages(days=days)
    
    if result["success"]:
        pages_summary = "\n".join([
            f"- [{p['title']}]({p['url']})\n"
            f"  작성자: {p['created_by']['name']} | 수정: {p['last_edited_time'][:10]}"
            for p in result["pages"][:15]
        ])
        
        if result["total_count"] > 15:
            pages_summary += f"\n\n... 외 {result['total_count'] - 15}개 페이지"
        
        return f"🕒 {result['message']}\n\n{pages_summary}"
    else:
        return f"❌ {result['message']}"


@tool
async def search_all_notion_pages_with_content() -> str:
    """
    모든 Notion 페이지의 메타데이터와 내용을 검색합니다.
    테크니컬 라이팅 도구로 전달하여 내용을 정제할 수 있습니다.
    
    Returns:
        전체 페이지 메타데이터 및 내용
    """
    result = await get_all_notion_pages(include_content=True)
    
    if result["success"]:
        pages_summary = "\n".join([
            f"- [{p['title']}]({p['url']})\n"
            f"  작성자: {p['created_by']['name']} | 내용 길이: {p.get('content_length', 0)}자"
            for p in result["pages"][:10]
        ])
        
        if result["total_count"] > 10:
            pages_summary += f"\n\n... 외 {result['total_count'] - 10}개 페이지"
        
        return f"📊 {result['message']}\n\n{pages_summary}"
    else:
        return f"❌ {result['message']}"


@tool
async def search_recent_notion_pages_with_content(days: int = 7) -> str:
    """
    최근 며칠 동안 생성되거나 수정된 Notion 페이지의 메타데이터와 내용을 검색합니다.
    테크니컬 라이팅 도구로 전달하여 내용을 정제할 수 있습니다.
    
    Args:
        days: 며칠 전까지 검색할지 (기본값: 7일)
    
    Returns:
        최근 페이지 메타데이터 및 내용
    """
    result = await get_recent_notion_pages(days=days, include_content=True)
    
    if result["success"]:
        pages_summary = "\n".join([
            f"- [{p['title']}]({p['url']})\n"
            f"  작성자: {p['created_by']['name']} | 내용 길이: {p.get('content_length', 0)}자"
            for p in result["pages"][:10]
        ])
        
        if result["total_count"] > 10:
            pages_summary += f"\n\n... 외 {result['total_count'] - 10}개 페이지"
        
        return f"🕒 {result['message']}\n\n{pages_summary}"
    else:
        return f"❌ {result['message']}"
