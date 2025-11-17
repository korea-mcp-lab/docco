"""
Jira Tools - Jira API를 활용한 이슈 관리
"""
from fastapi import HTTPException
from typing import Optional
from langchain_core.tools import tool
from jira import JIRA
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import crud_team, crud_token
from app.models.tokens import TokenSource
from app.db.session import get_db_session

async def get_jira_client(team_id: int, user_id: int, db: AsyncSession) -> JIRA:
    is_member = await crud_team.is_user_in_team(db, user_id, team_id)
    if not is_member:
        raise HTTPException(status_code=403,
                            detail="해당 팀의 Jira 토큰을 조회할 권한이 없습니다.")

    token = await crud_token.get_token_by_team_and_source(db, team_id,
                                                          TokenSource.JIRA)
    if not token or not token.api_token or not token.email:
        raise HTTPException(status_code=404,
                            detail="Jira 토큰 또는 이메일이 존재하지 않습니다.")

    return JIRA(server=token.project_name,
                basic_auth=(token.email, token.api_token))


@tool
async def jira_list_projects(team_id: int, user_id: int) -> str:
    """Jira 프로젝트 목록 조회"""
    jira = await get_jira_client(team_id, user_id)
    projects = jira.projects()
    if not projects:
        return "🔍 사용 가능한 Jira 프로젝트가 없습니다."
    result = f"📋 Jira 프로젝트 목록 ({len(projects)}개):\n\n"
    for project in projects:
        result += f"• {project.key}: {project.name}\n"
    return result



@tool
async def jira_create_issue(
    team_id: int,
    user_id: int,
    summary: str,
    description: Optional[str] = None,
    issue_type: str = "Task",
    project_key: Optional[str] = None
) -> str:
    """DB 토큰으로 Jira 이슈 생성"""
    async with get_db_session() as db:
        jira = await get_jira_client(team_id, user_id, db)

        token = await crud_token.get_token_by_team_and_source(db, team_id, TokenSource.JIRA)
        proj_key = project_key or token.project_name
        if not proj_key:
            return "❌ 프로젝트 키가 지정되지 않았습니다."

        issue_dict = {
            'project': {'key': proj_key},
            'summary': summary,
            'description': description or '',
            'issuetype': {'name': issue_type},
        }
        issue = jira.create_issue(fields=issue_dict)

        return (
            f"✅ Jira 이슈 생성 완료\n"
            f"프로젝트: {proj_key}\n"
            f"키: {issue.key}\n"
            f"제목: {summary}\n"
            f"URL: {issue.permalink()}"
        )

@tool
async def jira_search_issues(
    team_id: int,
    user_id: int,
    jql: str,
    max_results: int = 50
) -> str:
    """
    Jira에서 JQL 쿼리를 이용해 이슈를 검색합니다.
    """
    async with get_db_session() as db:
        jira = await get_jira_client(team_id, user_id, db)

        issues = jira.search_issues(jql, maxResults=max_results)

        if not issues:
            return f"🔍 JQL 쿼리 '{jql}'에 대한 결과가 없습니다."

        result = f"🔍 Jira 이슈 검색 결과 ({len(issues)}개):\n\n"
        for issue in issues[:10]:
            result += f"• [{issue.key}] {issue.fields.summary}\n"
            result += (
                f"  상태: {issue.fields.status.name} | "
                f"담당자: {getattr(issue.fields.assignee, 'displayName', '없음')}\n\n"
            )

        return result


@tool
async def jira_update_issue(
    team_id: int,
    user_id: int,
    issue_key: str,
    summary: Optional[str] = None,
    description: Optional[str] = None,
    status: Optional[str] = None
) -> str:
    """
    Jira 이슈의 제목, 설명, 상태를 업데이트합니다.
    """
    async with get_db_session() as db:
        jira = await get_jira_client(team_id, user_id, db)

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

@tool
async def jira_add_comment(
    team_id: int,
    user_id: int,
    issue_key: str,
    comment: str
) -> str:
    """
    Jira 이슈에 댓글을 추가합니다.
    """
    async with get_db_session() as db:
        jira = await get_jira_client(team_id, user_id, db)
        jira.add_comment(issue_key, comment)
        return f"✅ Jira 이슈 {issue_key}에 댓글 추가 완료"