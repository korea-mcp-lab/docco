import os
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from fastmcp import FastMCP
from notion_client import Client

load_dotenv()
mcp = FastMCP("Notion MCP Server")

# ---------------------------------------------
# 🔑 Notion API 클라이언트 생성
# ---------------------------------------------
def _get_notion_client() -> Client:
    api_key = os.getenv("NOTION_API_KEY")
    if not api_key:
        raise RuntimeError("NOTION_API_KEY가 설정되지 않았습니다.")
    return Client(auth=api_key)

# ---------------------------------------------
# 🧩 페이지 제목 추출 유틸
# ---------------------------------------------
def _page_title_from(obj: Dict[str, Any]) -> str:
    props = obj.get("properties", {}) or {}
    for v in props.values():
        if v and v.get("type") == "title":
            rich = v.get("title") or []
            return "".join([t.get("plain_text", "") for t in rich]) or "(제목 없음)"
    if obj.get("object") == "database":
        title = obj.get("title") or []
        return "".join([t.get("plain_text", "") for t in title]) or "(데이터베이스)"
    return "(제목 없음)"

# ---------------------------------------------
# 🧱 메타데이터 추출 유틸
# ---------------------------------------------
def _parse_page_metadata(page: Dict[str, Any]) -> Dict[str, Any]:
    parent = page.get("parent", {})
    icon = page.get("icon", {})
    cover = page.get("cover", {})

    def extract_icon_url(icon_obj):
        if not icon_obj: return None
        if icon_obj.get("type") == "emoji":
            return icon_obj.get("emoji")
        if icon_obj.get("type") == "file":
            return icon_obj["file"]["url"]
        if icon_obj.get("type") == "external":
            return icon_obj["external"]["url"]
        return None

    def extract_cover_url(cover_obj):
        if not cover_obj: return None
        if cover_obj.get("type") == "file":
            return cover_obj["file"]["url"]
        if cover_obj.get("type") == "external":
            return cover_obj["external"]["url"]
        return None

    return {
        "id": page.get("id"),
        "title": _page_title_from(page),
        "created_time": page.get("created_time"),
        "last_edited_time": page.get("last_edited_time"),
        "archived": page.get("archived", False),
        "parent_type": parent.get("type"),
        "parent_id": parent.get(parent.get("type")) if parent.get("type") else None,
        "icon": extract_icon_url(icon),
        "cover": extract_cover_url(cover),
        "url": page.get("url"),
    }

# ---------------------------------------------
# 🧠 기존 도구들
# ---------------------------------------------
@mcp.tool
def search_notion(query: str) -> dict:
    """Notion에서 키워드로 페이지/데이터베이스 검색"""
    try:
        client = _get_notion_client()
        result = client.search(query=query)
        items = []
        for r in result.get("results", []):
            items.append({
                "id": r.get("id"),
                "object": r.get("object"),
                "title": _page_title_from(r),
            })
        return {"count": len(items), "results": items}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool
def get_page_content(page_id: str) -> dict:
    """Notion 페이지의 텍스트 콘텐츠를 추출"""
    try:
        client = _get_notion_client()
        blocks = client.blocks.children.list(block_id=page_id)
        texts = []
        for b in blocks.get("results", []):
            rich_text = None
            for key in ["paragraph", "heading_1", "heading_2", "heading_3"]:
                if key in b:
                    rich_text = b[key].get("rich_text", [])
                    break
            if rich_text:
                texts.append("".join([r.get("plain_text", "") for r in rich_text]))
        page = client.pages.retrieve(page_id=page_id)
        title = _page_title_from(page)
        return {"page_id": page_id, "title": title, "text": "\n".join(texts)}
    except Exception as e:
        return {"error": str(e)}

# ---------------------------------------------
# 🆕 새로운 MCP Tool: get_page_metadata
# ---------------------------------------------
@mcp.tool
def get_page_metadata(page_id: str) -> dict:
    """Notion 페이지의 메타데이터(생성일, 수정일, 커버, 아이콘 등) 조회"""
    try:
        client = _get_notion_client()
        page = client.pages.retrieve(page_id=page_id)
        metadata = _parse_page_metadata(page)
        return metadata
    except Exception as e:
        return {"error": str(e), "page_id": page_id}