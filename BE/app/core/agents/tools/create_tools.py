"""
CreateAgent Tools - 리소스 생성 전문 도구
Model: GPT-4o (정확성 중요)
"""
from typing import List
from langchain_core.tools import BaseTool

# Import specific tools for creation
from app.core.agents.tools.platforms.jira_tools import jira_create_issue, jira_update_issue, jira_add_comment
from app.core.agents.tools.platforms.github_tools import github_create_issue
from app.core.agents.tools.platforms.notion_tools import notion_create_page

# CreateAgent 전용 도구 목록
CREATE_TOOLS: List[BaseTool] = [
    # Jira 생성/수정
    jira_create_issue,
    jira_update_issue,
    jira_add_comment,
    
    # GitHub 생성
    github_create_issue,
    
    # Notion 생성
    notion_create_page,
]

CREATE_AGENT_DESCRIPTION = """당신은 CreateAgent입니다. 리소스 생성 전문 에이전트로서 다음 작업을 수행합니다:

**역할:**
- Jira 티켓, GitHub 이슈, Notion 페이지 생성
- 정확하고 구조화된 리소스 생성
- 생성된 리소스의 검증 및 확인

**사용 가능한 도구:**
- Jira: 이슈 생성, 업데이트, 코멘트 추가
- GitHub: 이슈 생성
- Notion: 페이지 생성

**작업 방식:**
1. 생성 요청 내용 분석
2. 필수 필드 확인 및 검증
3. 적절한 포맷으로 리소스 생성
4. 생성 결과 확인 및 보고

**주의사항:**
- 모든 필수 필드가 제공되었는지 확인
- 생성 전 내용 검토
- 생성 후 성공 여부 확인
"""
