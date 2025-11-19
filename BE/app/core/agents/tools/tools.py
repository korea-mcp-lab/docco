"""
통합 Tools - 모든 LangChain 도구를 중앙에서 관리
"""

from typing import List
from langchain_core.tools import BaseTool

# Notion 도구
from app.core.agents.tools.platforms.notion_tools import (
    notion_search_all_pages,
    notion_search_pages_by_date,
    notion_search_recent_pages,
    notion_search_all_pages_with_content,
    notion_search_recent_pages_with_content,
    notion_create_page
)

# Discord 도구
from app.core.agents.tools.platforms.discord_tools import (
    discord_send_message,
    discord_get_messages
)


# Jira 도구
from app.core.agents.tools.platforms.jira_tools import (
    jira_list_projects,
    jira_create_issue,
    jira_search_issues,
    jira_add_comment,
    jira_get_issue_details,
    jira_transition_issue
)

# Mattermost 도구
from app.core.agents.tools.platforms.mattermost_tools import (
    mattermost_read_channel,
    mattermost_send_message,
)

# GitHub 도구
from app.core.agents.tools.platforms.github_tools import (
    github_create_issue,
    github_list_issues,
    github_get_repo_info,
    github_list_repos,
    github_get_issue_details
)

# Multi-Agent 도구 임포트
from app.core.agents.tools.fetch_tools import FETCH_TOOLS, FETCH_AGENT_DESCRIPTION
from app.core.agents.tools.create_tools import CREATE_TOOLS, CREATE_AGENT_DESCRIPTION
from app.core.agents.tools.send_tools import SEND_TOOLS, SEND_AGENT_DESCRIPTION
from app.core.agents.tools.analyze_tools import ANALYZE_TOOLS, ANALYZE_AGENT_DESCRIPTION
from app.core.agents.tools.common_tools import COMMON_TOOLS, COMMON_AGENT_DESCRIPTION


# ============================================================ 
# 전체 도구 목록
# ============================================================ 
ALL_TOOLS: List[BaseTool] = [
    # Notion 도구 (6개)
    notion_search_all_pages,
    notion_search_pages_by_date,
    notion_search_recent_pages,
    notion_search_all_pages_with_content,
    notion_search_recent_pages_with_content,
    notion_create_page,
    
    # Discord 도구 (2개)
    discord_send_message,
    discord_get_messages,

    
    # Jira 도구 (5개)
    jira_list_projects,
    jira_create_issue,
    jira_search_issues,
    jira_add_comment,
    jira_get_issue_details,
    jira_transition_issue,

    # Mattermost 도구 (2개)
    mattermost_read_channel,
    mattermost_send_message,

    # GitHub 도구 (3개)
    github_create_issue,
    github_list_issues,
    github_get_repo_info,
    github_list_repos,
    github_get_issue_details
]

SUPERVISOR_TOOLS: List[BaseTool] = [

    # Discord 도구 (2개)
    # discord_send_message: 디스코드 채널에 메시지 전송 
    # discord_get_messages: 디스코드 채널에서 최근 메시지 가져오기
    discord_send_message,
    discord_get_messages,
    
    # Jira 도구 (5개)
    # jira_list_projects: Jira 프로젝트 목록 가져오기
    # jira_create_issue: Jira 이슈 생성
    # jira_add_comment: Jira 이슈에 댓글 추가
    jira_list_projects,
    jira_create_issue,
    jira_search_issues,
    jira_add_comment,
    
    # Mattermost 도구 (2개)
    # mattermost_read_channel: Mattermost 채널에서 최근 메시지 가져오기
    # mattermost_send_message: Mattermost 채널에 메시지 전송
    mattermost_read_channel,
    mattermost_send_message,

    # GitHub 도구 (3개)
    # github_create_issue: GitHub 이슈 생성
    # github_list_issues: GitHub 리포지토리의 이슈 목록 가져오기
    # github_get_repo_info: GitHub 리포지토리 정보 가져오기
    github_create_issue,
    github_list_issues,
    github_get_repo_info
]


# ============================================================ 
# 카테고리별 도구 그룹
# ============================================================ 
NOTION_TOOLS = ALL_TOOLS[0:6]
DISCORD_TOOLS = ALL_TOOLS[6:8]
SLACK_TOOLS = ALL_TOOLS[8:11]
JIRA_TOOLS = ALL_TOOLS[11:16]
MATTERMOST_TOOLS = ALL_TOOLS[16:19]
GITHUB_TOOLS = ALL_TOOLS[19:22]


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


# ============================================================ 
# 에이전트별 도구 매핑
# ============================================================ 
AGENT_TOOLS = {
    "CommonAgent": {
        "tools": COMMON_TOOLS,
        "description": COMMON_AGENT_DESCRIPTION,
        "model": "gpt-4o-mini",
    },
    "FetchAgent": {
        "tools": FETCH_TOOLS,
        "description": FETCH_AGENT_DESCRIPTION,
        "model": "gpt-4o",
    },
    "CreateAgent": {
        "tools": CREATE_TOOLS,
        "description": CREATE_AGENT_DESCRIPTION,
        "model": "gpt-4o",
    },
    "SendAgent": {
        "tools": SEND_TOOLS,
        "description": SEND_AGENT_DESCRIPTION,
        "model": "gpt-4o-mini",
    },
    "AnalyzeAgent": {
        "tools": ANALYZE_TOOLS,
        "description": ANALYZE_AGENT_DESCRIPTION,
        "model": "gpt-4o",
    },
}


def get_agent_tools(agent_name: str):
    """특정 에이전트의 도구 목록 반환"""
    if agent_name not in AGENT_TOOLS:
        raise ValueError(f"Unknown agent: {agent_name}. Available: {list(AGENT_TOOLS.keys())}")
    return AGENT_TOOLS[agent_name]["tools"]


def get_agent_config(agent_name: str):
    """특정 에이전트의 전체 설정 반환"""
    if agent_name not in AGENT_TOOLS:
        raise ValueError(f"Unknown agent: {agent_name}. Available: {list(AGENT_TOOLS.keys())}")
    return AGENT_TOOLS[agent_name]


def get_all_agent_names():
    """모든 에이전트 이름 반환"""
    return list(AGENT_TOOLS.keys())


if __name__ == "__main__":
    print_tool_summary()
