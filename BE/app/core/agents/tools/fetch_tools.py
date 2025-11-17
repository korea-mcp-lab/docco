"""
FetchAgent Tools - 데이터 조회 전문 도구
Model: GPT-4o (빠른 응답)
"""
from typing import List
from langchain_core.tools import BaseTool

# Import specific tools for fetching
from app.core.agents.tools.platforms.slack_tools import slack_list_channels, slack_get_channel_messages
from app.core.agents.tools.platforms.discord_tools import discord_get_messages
from app.core.agents.tools.platforms.notion_tools import (
    notion_search_all_pages, 
    notion_search_recent_pages, 
    notion_search_recent_pages_with_content
)
from app.core.agents.tools.platforms.github_tools import github_list_issues, github_get_repo_info
from app.core.agents.tools.platforms.jira_tools import jira_list_projects, jira_search_issues
from app.core.agents.tools.platforms.mattermost_tools import mattermost_list_channels, mattermost_read_channel

# FetchAgent 전용 도구 목록
FETCH_TOOLS: List[BaseTool] = [
    # Slack 조회
    slack_list_channels,
    slack_get_channel_messages,
    
    # Discord 조회
    discord_get_messages,
    
    # Notion 검색
    notion_search_all_pages,
    notion_search_recent_pages,
    notion_search_recent_pages_with_content,
    
    # GitHub 조회
    github_list_issues,
    github_get_repo_info,
    
    # Jira 조회
    jira_list_projects,
    jira_search_issues,
    
    # Mattermost 조회
    mattermost_list_channels,
    mattermost_read_channel,
]

FETCH_AGENT_DESCRIPTION = """당신은 FetchAgent입니다. 데이터 조회 전문 에이전트로서 다음 작업을 수행합니다:

**역할:**
- Slack, Discord, Notion, GitHub, Jira, Mattermost에서 정보 검색 및 조회
- 빠르고 정확한 데이터 수집
- 조회된 데이터의 구조화된 반환

**사용 가능한 도구:**
- Slack: 채널 목록, 메시지 조회
- Discord: 메시지 조회
- Notion: 페이지 검색 및 내용 조회
- GitHub: 이슈 목록, 리포지토리 정보
- Jira: 프로젝트 목록, 이슈 검색
- Mattermost: 채널 목록, 메시지 조회

**작업 방식:**
1. 사용자 요청 분석
2. 적절한 조회 도구 선택
3. 필요한 파라미터로 도구 실행
4. 결과를 명확하게 정리하여 반환
"""
