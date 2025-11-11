"""
Notion Tools - Notion API를 활용한 페이지 검색 및 조회
"""
import os
import asyncio
from typing import List, Optional
from datetime import datetime, timedelta
from langchain_core.tools import tool
from notion_client import AsyncClient
from dotenv import load_dotenv

load_dotenv()


def get_notion_client() -> AsyncClient:
    """Notion 클라이언트 초기화"""
    api_key = os.getenv("NOTION_API_KEY")
    if not api_key:
        raise ValueError("NOTION_API_KEY가 설정되지 않았습니다.")
    return AsyncClient(auth=api_key)


async def _search_all_notion_pages_async() -> str:
    """내부 async 함수: 모든 Notion 페이지 검색"""
    try:
        client = get_notion_client()
        response = await client.search(filter={"property": "object", "value": "page"})
        
        pages = response.get("results", [])
        if not pages:
            return "🔍 Notion에서 페이지를 찾을 수 없습니다."
        
        result = f"📄 Notion 페이지 목록 ({len(pages)}개):\n\n"
        for page in pages[:10]:
            title = "제목 없음"
            if "properties" in page:
                title_prop = page["properties"].get("title") or page["properties"].get("Name") or page["properties"].get("이름")
                if title_prop:
                    title_list = title_prop.get("title", [])
                    if title_list:
                        title = title_list[0].get("plain_text", "제목 없음")
            
            result += f"• {title}\n"
            result += f"  ID: {page['id']}\n"
            result += f"  URL: {page.get('url', 'N/A')}\n\n"
        
        return result
        
    except Exception as e:
        return f"❌ Notion 검색 실패: {str(e)}"


@tool
def notion_search_all_pages() -> str:
    """모든 Notion 페이지를 검색합니다."""
    return asyncio.run(_search_all_notion_pages_async())


async def _search_notion_pages_by_date_async(start_date: str, end_date: str) -> str:
    """내부 async 함수: 날짜 범위로 Notion 페이지 검색"""
    try:
        client = get_notion_client()
        response = await client.search(
            filter={"property": "object", "value": "page"},
            sort={"direction": "descending", "timestamp": "last_edited_time"}
        )
        
        pages = response.get("results", [])
        if not pages:
            return "🔍 해당 기간에 페이지를 찾을 수 없습니다."
        
        start = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
        end = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        filtered_pages = []
        for page in pages:
            last_edited = datetime.fromisoformat(page["last_edited_time"].replace('Z', '+00:00'))
            if start <= last_edited <= end:
                filtered_pages.append(page)
        
        if not filtered_pages:
            return f"🔍 {start_date}부터 {end_date} 사이에 페이지를 찾을 수 없습니다."
        
        result = f"📄 Notion 페이지 ({len(filtered_pages)}개):\n\n"
        for page in filtered_pages[:10]:
            title = "제목 없음"
            if "properties" in page:
                title_prop = page["properties"].get("title") or page["properties"].get("Name")
                if title_prop:
                    title_list = title_prop.get("title", [])
                    if title_list:
                        title = title_list[0].get("plain_text", "제목 없음")
            
            result += f"• {title}\n"
            result += f"  마지막 수정: {page['last_edited_time']}\n\n"
        
        return result
        
    except Exception as e:
        return f"❌ Notion 날짜 검색 실패: {str(e)}"


@tool
def notion_search_pages_by_date(start_date: str, end_date: str) -> str:
    """특정 날짜 범위의 Notion 페이지를 검색합니다."""
    return asyncio.run(_search_notion_pages_by_date_async(start_date, end_date))


async def _search_recent_notion_pages_async(days: int = 7) -> str:
    """내부 async 함수: 최근 N일 이내의 Notion 페이지 검색"""
    try:
        client = get_notion_client()
        response = await client.search(
            filter={"property": "object", "value": "page"},
            sort={"direction": "descending", "timestamp": "last_edited_time"}
        )
        
        pages = response.get("results", [])
        if not pages:
            return "🔍 최근 페이지를 찾을 수 없습니다."
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        recent_pages = []
        for page in pages:
            last_edited = datetime.fromisoformat(page["last_edited_time"].replace('Z', '+00:00'))
            if last_edited.replace(tzinfo=None) >= cutoff_date:
                recent_pages.append(page)
        
        if not recent_pages:
            return f"🔍 최근 {days}일 이내의 페이지를 찾을 수 없습니다."
        
        result = f"📄 최근 {days}일 이내의 Notion 페이지 ({len(recent_pages)}개):\n\n"
        for page in recent_pages[:10]:
            title = "제목 없음"
            if "properties" in page:
                title_prop = page["properties"].get("title") or page["properties"].get("Name") or page["properties"].get("이름")
                if title_prop:
                    title_list = title_prop.get("title", [])
                    if title_list:
                        title = title_list[0].get("plain_text", "제목 없음")
            
            result += f"• {title}\n"
            result += f"  마지막 수정: {page['last_edited_time']}\n"
            result += f"  ID: {page['id']}\n\n"
        
        return result
        
    except Exception as e:
        return f"❌ Notion 최근 검색 실패: {str(e)}"


@tool
def notion_search_recent_pages(days: int = 7) -> str:
    """최근 N일 이내에 수정된 Notion 페이지를 검색합니다."""
    return asyncio.run(_search_recent_notion_pages_async(days))


async def _search_all_notion_pages_with_content_async() -> str:
    """내부 async 함수: 모든 Notion 페이지를 내용과 함께 검색"""
    try:
        client = get_notion_client()
        response = await client.search(filter={"property": "object", "value": "page"})
        
        pages = response.get("results", [])
        if not pages:
            return "🔍 Notion에서 페이지를 찾을 수 없습니다."
        
        result = f"📄 Notion 페이지 목록 (내용 포함, {len(pages)}개):\n\n"
        for page in pages[:5]:
            title = "제목 없음"
            if "properties" in page:
                title_prop = page["properties"].get("title") or page["properties"].get("Name")
                if title_prop:
                    title_list = title_prop.get("title", [])
                    if title_list:
                        title = title_list[0].get("plain_text", "제목 없음")
            
            result += f"• {title}\n"
            result += f"  ID: {page['id']}\n"
            
            try:
                blocks = await client.blocks.children.list(block_id=page['id'])
                content_blocks = blocks.get("results", [])
                
                content = ""
                for block in content_blocks[:3]:
                    block_type = block.get("type")
                    if block_type in block:
                        text_array = block[block_type].get("rich_text", [])
                        for text_obj in text_array:
                            content += text_obj.get("plain_text", "")
                
                if content:
                    result += f"  내용: {content[:200]}...\n"
                
            except:
                result += "  내용: (조회 실패)\n"
            
            result += "\n"
        
        return result
        
    except Exception as e:
        return f"❌ Notion 검색 실패: {str(e)}"


@tool
def notion_search_all_pages_with_content() -> str:
    """모든 Notion 페이지를 내용과 함께 검색합니다."""
    return asyncio.run(_search_all_notion_pages_with_content_async())


async def _search_recent_notion_pages_with_content_async(days: int = 7) -> str:
    """내부 async 함수: 최근 N일 이내의 Notion 페이지를 내용과 함께 검색"""
    try:
        client = get_notion_client()
        response = await client.search(
            filter={"property": "object", "value": "page"},
            sort={"direction": "descending", "timestamp": "last_edited_time"}
        )
        
        pages = response.get("results", [])
        if not pages:
            return "🔍 최근 페이지를 찾을 수 없습니다."
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        recent_pages = []
        for page in pages:
            last_edited = datetime.fromisoformat(page["last_edited_time"].replace('Z', '+00:00'))
            if last_edited.replace(tzinfo=None) >= cutoff_date:
                recent_pages.append(page)
        
        if not recent_pages:
            return f"🔍 최근 {days}일 이내의 페이지를 찾을 수 없습니다."
        
        result = f"📄 최근 {days}일 이내의 Notion 페이지 ({len(recent_pages)}개)를 찾았습니다.\n"
        result += "아래는 회의록 내용입니다. 이를 분석하여 필요한 작업을 진행하세요.\n\n"
        
        for idx, page in enumerate(recent_pages[:10], 1):
            title = "제목 없음"
            if "properties" in page:
                title_prop = page["properties"].get("title") or page["properties"].get("Name") or page["properties"].get("이름")
                if title_prop:
                    title_list = title_prop.get("title", [])
                    if title_list:
                        title = title_list[0].get("plain_text", "제목 없음")
            
            result += f"=== 회의록 {idx}: {title} ===\n"
            result += f"마지막 수정: {page['last_edited_time']}\n"
            
            try:
                blocks = await client.blocks.children.list(block_id=page['id'])
                content_blocks = blocks.get("results", [])
                
                content = ""
                for block in content_blocks[:8]:  # 더 많은 블록 읽기
                    block_type = block.get("type")
                    if block_type in block:
                        text_array = block[block_type].get("rich_text", [])
                        for text_obj in text_array:
                            content += text_obj.get("plain_text", "")
                        content += "\n"
                
                if content:
                    result += f"내용:\n{content[:500]}\n"
                else:
                    result += "내용: (비어있음)\n"
                
            except Exception as e:
                result += f"내용: (조회 실패: {str(e)})\n"
            
            result += "\n" + "="*50 + "\n\n"
        
        # 다음 액션 힌트 추가
        result += "\n💡 다음 단계: 위 회의록 내용을 분석하여 필요한 작업(Jira 티켓 생성 등)을 진행하세요.\n"
        result += "예: jira_create_issue를 사용하여 각 회의록의 액션 아이템에 대한 티켓 생성\n"
        
        return result
        
    except Exception as e:
        return f"❌ Notion 최근 검색 실패: {str(e)}"


@tool
def notion_search_recent_pages_with_content(days: int = 7) -> str:
    """최근 N일 이내에 수정된 Notion 페이지를 내용과 함께 검색합니다."""
    return asyncio.run(_search_recent_notion_pages_with_content_async(days))


@tool
def notion_create_page(title: str, content: str, parent_page_id: str = None) -> str:
    """Notion에 새로운 페이지를 생성합니다.
    
    Args:
        title: 페이지 제목
        content: 페이지 내용 (마크다운 형식)
        parent_page_id: 상위 페이지 ID (선택사항)
    
    Returns:
        생성된 페이지 정보 (URL 포함)
    """
    # 실제 Notion API 구현이 필요한 경우 여기에 추가
    # 현재는 플레이스홀더
    return f"Notion 페이지 생성 기능은 아직 구현되지 않았습니다. (제목: {title})"
