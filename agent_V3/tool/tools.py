"""
통합 Tools - 모든 LangChain 도구를 중앙에서 관리
"""

from typing import List
from langchain_core.tools import BaseTool

# Notion 도구
from tool.notion_tools import (
    search_all_notion_pages,
    search_notion_pages_by_date,
    search_recent_notion_pages,
    search_all_notion_pages_with_content,
    search_recent_notion_pages_with_content
)

# Discord 도구
from tool.discord_tools import (
    discord_send_message,
    discord_get_messages
)

# Slack 도구
from tool.slack_tools import (
    slack_post_message,
    slack_list_channels,
    slack_get_channel_messages
)

# Jira 도구
from tool.jira_tools import (
    jira_list_projects,
    jira_create_issue,
    jira_search_issues,
    jira_update_issue,
    jira_add_comment
)

# Mattermost 도구
from tool.mattermost_tools import (
    mattermost_read_channel,
    mattermost_send_message,
    mattermost_list_channels
)

# GitHub 도구
from tool.github_tools import (
    github_create_issue,
    github_list_issues,
    github_get_repo_info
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
    
    # Slack 도구 (3개)
    slack_post_message,
    slack_list_channels,
    slack_get_channel_messages,
    
    # Jira 도구 (5개)
    jira_list_projects,
    jira_create_issue,
    jira_search_issues,
    jira_update_issue,
    jira_add_comment,
    
    # Mattermost 도구 (3개)
    mattermost_read_channel,
    mattermost_send_message,
    mattermost_list_channels,
    
    # GitHub 도구 (3개)
    github_create_issue,
    github_list_issues,
    github_get_repo_info
]


# ============================================================
# 카테고리별 도구 그룹
# ============================================================
NOTION_TOOLS = ALL_TOOLS[0:5]
DISCORD_TOOLS = ALL_TOOLS[5:7]
SLACK_TOOLS = ALL_TOOLS[7:10]
JIRA_TOOLS = ALL_TOOLS[10:15]
MATTERMOST_TOOLS = ALL_TOOLS[15:18]
GITHUB_TOOLS = ALL_TOOLS[18:21]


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