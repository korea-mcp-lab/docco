"""
Jira Tools - config 기반 토큰 관리
"""
from typing import Optional
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from app.models.tokens import TokenSource
from app.core.config import settings

try:
    from jira import JIRA, JIRAError
    JIRA_AVAILABLE = True
except ImportError:
    JIRA_AVAILABLE = False
    JIRA = None
    JIRAError = Exception


def get_jira_client(config: RunnableConfig):
    """config에서 Jira 토큰을 가져와 클라이언트 생성"""
    if not JIRA_AVAILABLE:
        raise ValueError("jira 라이브러리가 설치되지 않았습니다.")
    
    api_tokens = config.get("configurable", {}).get("api_tokens", {})
    jira_token = api_tokens.get(TokenSource.JIRA)
    
    if not jira_token:
        raise ValueError("Jira 토큰이 설정되지 않았습니다.")
    
    # Jira 설정 (환경변수)
    jira_server = settings.JIRA_SERVER if hasattr(settings, 'JIRA_SERVER') else None
    jira_email = settings.JIRA_EMAIL if hasattr(settings, 'JIRA_EMAIL') else None
    
    if not jira_server or not jira_email:
        raise ValueError("JIRA_SERVER 또는 JIRA_EMAIL이 설정되지 않았습니다.")
    
    return JIRA(server=jira_server, basic_auth=(jira_email, jira_token))


@tool
def jira_list_projects(config: RunnableConfig) -> str:
    """사용 가능한 Jira 프로젝트 목록을 조회합니다."""
    try:
        jira = get_jira_client(config)
        projects = jira.projects()
        
        if not projects:
            return "🔍 사용 가능한 Jira 프로젝트가 없습니다."
        
        result = f"📋 Jira 프로젝트 목록 ({len(projects)}개):\n\n"
        for project in projects:
            result += f"• {project.key}: {project.name}\n"
        
        return result
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except JIRAError as e:
        return f"❌ Jira API 오류: {str(e)}"
    except Exception as e:
        return f"❌ Jira 프로젝트 목록 조회 실패: {str(e)}"


@tool
def jira_create_issue(summary: str, description: Optional[str], issue_type: str, project_key: str, config: RunnableConfig) -> str:
    """Jira 이슈를 생성합니다.
    
    Args:
        summary: 이슈 제목
        description: 이슈 설명
        issue_type: 이슈 타입 (Task, Bug, Story 등)
        project_key: 프로젝트 키 (예: PROJ)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        생성된 이슈 정보
    """
    try:
        jira = get_jira_client(config)
        
        if not project_key:
            return "❌ 프로젝트 키가 지정되지 않았습니다."
        
        issue_dict = {
            'project': {'key': project_key},
            'summary': summary,
            'description': description or '',
            'issuetype': {'name': issue_type},
        }
        
        issue = jira.create_issue(fields=issue_dict)
        
        return f"✅ Jira 이슈 생성 완료\n프로젝트: {project_key}\n키: {issue.key}\n제목: {summary}\nURL: {issue.permalink()}"
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except JIRAError as e:
        error_msg = str(e)
        if "valid project is required" in error_msg.lower():
            return f"❌ Jira 이슈 생성 실패: 유효하지 않은 프로젝트 키입니다 ('{project_key}')."
        return f"❌ Jira 이슈 생성 실패: {error_msg}"
    except Exception as e:
        return f"❌ Jira 이슈 생성 실패: {str(e)}"


@tool
def jira_search_issues(jql: str, max_results: int, config: RunnableConfig) -> str:
    """JQL(Jira Query Language)로 이슈를 검색합니다.
    
    Args:
        jql: JQL 쿼리 (예: "project = PROJ AND status = Open")
        max_results: 최대 결과 수
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        검색 결과
    """
    try:
        jira = get_jira_client(config)
        
        issues = jira.search_issues(jql, maxResults=max_results)
        
        if not issues:
            return f"🔍 JQL 쿼리 '{jql}'에 대한 결과가 없습니다."
        
        result = f"🔍 Jira 이슈 검색 결과 ({len(issues)}개):\n\n"
        for issue in issues[:10]:
            result += f"• [{issue.key}] {issue.fields.summary}\n"
            result += f"  상태: {issue.fields.status.name} | 담당자: {getattr(issue.fields.assignee, 'displayName', '없음')}\n\n"
        
        return result
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except JIRAError as e:
        return f"❌ Jira API 오류: {str(e)}"
    except Exception as e:
        return f"❌ Jira 이슈 검색 실패: {str(e)}"


@tool
def jira_update_issue(issue_key: str, summary: Optional[str], description: Optional[str], config: RunnableConfig) -> str:
    """Jira 이슈를 업데이트합니다.
    
    Args:
        issue_key: 이슈 키 (예: PROJ-123)
        summary: 새로운 제목 (선택)
        description: 새로운 설명 (선택)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        업데이트 결과
    """
    try:
        jira = get_jira_client(config)
        
        issue = jira.issue(issue_key)
        
        update_fields = {}
        if summary:
            update_fields['summary'] = summary
        if description:
            update_fields['description'] = description
        
        if not update_fields:
            return "❌ 업데이트할 필드가 없습니다."
        
        issue.update(fields=update_fields)
        
        return f"✅ Jira 이슈 업데이트 완료: {issue_key}\nURL: {issue.permalink()}"
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except JIRAError as e:
        return f"❌ Jira API 오류: {str(e)}"
    except Exception as e:
        return f"❌ Jira 이슈 업데이트 실패: {str(e)}"


@tool
def jira_add_comment(issue_key: str, comment: str, config: RunnableConfig) -> str:
    """Jira 이슈에 코멘트를 추가합니다.
    
    Args:
        issue_key: 이슈 키 (예: PROJ-123)
        comment: 코멘트 내용
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        코멘트 추가 결과
    """
    try:
        jira = get_jira_client(config)
        
        jira.add_comment(issue_key, comment)
        
        return f"✅ Jira 이슈 코멘트 추가 완료: {issue_key}"
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except JIRAError as e:
        return f"❌ Jira API 오류: {str(e)}"
    except Exception as e:
        return f"❌ Jira 코멘트 추가 실패: {str(e)}"
