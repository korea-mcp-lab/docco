"""
Jira Tools - Jira API를 활용한 이슈 관리
"""
import os
from typing import Optional, Dict, Any
from langchain_core.tools import tool
from jira import JIRA
from dotenv import load_dotenv

load_dotenv()


def get_jira_client() -> JIRA:
    """Jira 클라이언트 초기화"""
    server = os.getenv("JIRA_SERVER")
    email = os.getenv("JIRA_EMAIL")
    api_token = os.getenv("JIRA_API_TOKEN")
    
    if not all([server, email, api_token]):
        raise ValueError("JIRA_SERVER, JIRA_EMAIL, JIRA_API_TOKEN이 설정되지 않았습니다.")
    
    return JIRA(server=server, basic_auth=(email, api_token))


@tool
def jira_list_projects() -> str:
    """사용 가능한 Jira 프로젝트 목록을 조회합니다."""
    try:
        jira = get_jira_client()
        projects = jira.projects()
        
        if not projects:
            return "🔍 사용 가능한 Jira 프로젝트가 없습니다."
        
        result = f"📋 Jira 프로젝트 목록 ({len(projects)}개):\n\n"
        for project in projects:
            result += f"• {project.key}: {project.name}\n"
        
        default_proj = os.getenv("JIRA_PROJ_NAME")
        if default_proj:
            result += f"\n✅ 기본 프로젝트: {default_proj}"
        
        return result
        
    except Exception as e:
        return f"❌ Jira 프로젝트 목록 조회 실패: {str(e)}"


@tool
def jira_create_issue(summary: str, description: Optional[str] = None, issue_type: str = "Task", project_key: Optional[str] = None) -> str:
    """Jira 이슈를 생성합니다. 프로젝트 키가 없으면 환경변수(JIRA_PROJ_NAME)에서 가져옵니다."""
    try:
        jira = get_jira_client()
        
        # 프로젝트 키 결정 (파라미터 우선, 없으면 환경변수)
        proj_key = project_key or os.getenv("JIRA_PROJ_NAME")
        
        if not proj_key:
            return "❌ 프로젝트 키가 지정되지 않았습니다. JIRA_PROJ_NAME 환경변수를 설정하거나 project_key를 입력하세요.\n💡 jira_list_projects 도구로 사용 가능한 프로젝트를 확인할 수 있습니다."
        
        issue_dict = {
            'project': {'key': proj_key},
            'summary': summary,
            'description': description or '',
            'issuetype': {'name': issue_type},
        }
        
        issue = jira.create_issue(fields=issue_dict)
        
        return f"✅ Jira 이슈 생성 완료\n프로젝트: {proj_key}\n키: {issue.key}\n제목: {summary}\nURL: {issue.permalink()}"
        
    except Exception as e:
        error_msg = str(e)
        if "valid project is required" in error_msg.lower():
            return f"❌ Jira 이슈 생성 실패: 유효하지 않은 프로젝트 키입니다 ('{proj_key}').\n💡 jira_list_projects 도구로 올바른 프로젝트 키를 확인하세요."
        return f"❌ Jira 이슈 생성 실패: {error_msg}"


@tool
def jira_search_issues(jql: str, max_results: int = 50) -> str:
    """JQL(Jira Query Language)로 이슈를 검색합니다."""
    try:
        jira = get_jira_client()
        
        issues = jira.search_issues(jql, maxResults=max_results)
        
        if not issues:
            return f"🔍 JQL 쿼리 '{jql}'에 대한 결과가 없습니다."
        
        result = f"🔍 Jira 이슈 검색 결과 ({len(issues)}개):\n\n"
        for issue in issues[:10]:
            result += f"• [{issue.key}] {issue.fields.summary}\n"
            result += f"  상태: {issue.fields.status.name} | 담당자: {getattr(issue.fields.assignee, 'displayName', '없음')}\n\n"
        
        return result
        
    except Exception as e:
        return f"❌ Jira 이슈 검색 실패: {str(e)}"


@tool
def jira_update_issue(issue_key: str, summary: Optional[str] = None, description: Optional[str] = None, status: Optional[str] = None) -> str:
    """Jira 이슈를 업데이트합니다."""
    try:
        jira = get_jira_client()
        
        issue = jira.issue(issue_key)
        
        update_fields = {}
        if summary:
            update_fields['summary'] = summary
        if description:
            update_fields['description'] = description
        
        if update_fields:
            issue.update(fields=update_fields)
        
        if status:
            transitions = jira.transitions(issue)
            for t in transitions:
                if t['name'].lower() == status.lower():
                    jira.transition_issue(issue, t['id'])
                    break
        
        return f"✅ Jira 이슈 {issue_key} 업데이트 완료"
        
    except Exception as e:
        return f"❌ Jira 이슈 업데이트 실패: {str(e)}"


@tool
def jira_add_comment(issue_key: str, comment: str) -> str:
    """Jira 이슈에 댓글을 추가합니다."""
    try:
        jira = get_jira_client()
        
        jira.add_comment(issue_key, comment)
        
        return f"✅ Jira 이슈 {issue_key}에 댓글 추가 완료"
        
    except Exception as e:
        return f"❌ Jira 댓글 추가 실패: {str(e)}"
