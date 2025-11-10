"""
통합 Tools - 모든 LangChain 도구를 중앙에서 관리
"""
from typing import List
from langchain_core.tools import BaseTool

# Notion 도구
from agent_V3.tool.notion_search_tools import (
    search_all_notion_pages,
    search_notion_pages_by_date,
    search_recent_notion_pages,
    search_all_notion_pages_with_content,
    search_recent_notion_pages_with_content
)

# Discord 도구
from agent_V3.tool.discord_tools import (
    discord_send_message,
    discord_get_messages
)

# Slack 도구
from agent_V3.tool.slack_tools import (
    slack_send_message,
    slack_get_messages
)

# Jira 도구
from agent_V3.tool.jira_tools import (
    create_jira_ticket,
    get_jira_issue
)

# Mattermost 도구
from agent_V3.tool.mattermost_tools import (
    read_mattermost_channel,
    send_mattermost_message
)

# GitHub 도구
from agent_V3.tool.github_tools import (
    read_github_repository,
    list_github_repo_files
)


# ============================================================
# 전체 도구 목록
# ============================================================
ALL_TOOLS: List[BaseTool] = [
    # Notion 도구 (5개)
    search_all_notion_pages,
    search_notion_pages_by_date,
    search_recent_notion_pages,
    search_all_notion_pages_with_content,
    search_recent_notion_pages_with_content,
    
    # Discord 도구 (2개)
    discord_send_message,
    discord_get_messages,
    
    # Slack 도구 (2개)
    slack_send_message,
    slack_get_messages,
    
    # Jira 도구 (2개)
    create_jira_ticket,
    get_jira_issue,
    
    # Mattermost 도구 (2개)
    read_mattermost_channel,
    send_mattermost_message,
    
    # GitHub 도구 (2개)
    read_github_repository,
    list_github_repo_files,
]


# ============================================================
# 카테고리별 도구 그룹
# ============================================================
NOTION_TOOLS = ALL_TOOLS[0:5]
DISCORD_TOOLS = ALL_TOOLS[5:7]
SLACK_TOOLS = ALL_TOOLS[7:9]
JIRA_TOOLS = ALL_TOOLS[9:11]  # 2개로 변경
MATTERMOST_TOOLS = ALL_TOOLS[11:13]  # 인덱스 조정
GITHUB_TOOLS = ALL_TOOLS[13:15]  # 인덱스 조정


# ============================================================
# 도구 선택 헬퍼 함수
# ============================================================
def get_tools_by_category(categories: List[str]) -> List[BaseTool]:
    """
    카테고리별로 도구 선택
    
    Args:
        categories: 카테고리 목록 (예: ["notion", "slack", "github"])
    
    Returns:
        선택된 도구 목록
    """
    category_map = {
        "notion": NOTION_TOOLS,
        "discord": DISCORD_TOOLS,
        "slack": SLACK_TOOLS,
        "jira": JIRA_TOOLS,
        "mattermost": MATTERMOST_TOOLS,
        "github": GITHUB_TOOLS,
    }
    
    selected_tools = []
    for category in categories:
        if category.lower() in category_map:
            selected_tools.extend(category_map[category.lower()])
    
    return selected_tools


def get_all_tool_names() -> List[str]:
    """모든 도구 이름 반환"""
    return [tool.name for tool in ALL_TOOLS]


def print_tool_summary():
    """도구 목록 요약 출력"""
    print("=" * 70)
    print("📚 통합 도구 목록")
    print("=" * 70)
    
    categories = [
        ("Notion", NOTION_TOOLS),
        ("Discord", DISCORD_TOOLS),
        ("Slack", SLACK_TOOLS),
        ("Jira", JIRA_TOOLS),
        ("Mattermost", MATTERMOST_TOOLS),
        ("GitHub", GITHUB_TOOLS),
    ]
    
    for category_name, tools in categories:
        print(f"\n🔧 {category_name} ({len(tools)}개)")
        for tool in tools:
            print(f"  • {tool.name}: {tool.description[:60]}...")
    
    print(f"\n{'=' * 70}")
    print(f"✅ 총 {len(ALL_TOOLS)}개의 도구가 등록되었습니다.")
    print("=" * 70)


if __name__ == "__main__":
    print_tool_summary()