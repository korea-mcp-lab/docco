import os
from typing import TypedDict, Annotated, Sequence
import operator
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from tool.tools import ALL_TOOLS
import logging

logger = logging.getLogger(__name__)

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    next: str

def create_supervisor():
    """LangGraph를 사용한 Supervisor Agent 생성
    
    create_agent를 사용하지 않는 이유:
    1. create_agent는 단일 도구 세트를 위한 간단한 래퍼입니다
    2. LangGraph의 StateGraph를 직접 사용하면:
       - 더 세밀한 제어가 가능 (조건부 라우팅, 복잡한 워크플로우)
       - 각 단계를 명시적으로 정의하여 디버깅 용이
       - 도구 실행 전후의 커스텀 로직 추가 가능
       - 멀티 에이전트 협업 패턴 구현 가능
    """
    
    # LLM 초기화
    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )
    
    # tools.py에서 정의된 모든 도구 사용
    all_tools = ALL_TOOLS
    
    logger.info(f"총 {len(all_tools)}개의 도구가 로드되었습니다: {[tool.name for tool in all_tools]}")
    
    # LLM에 도구 바인딩
    llm_with_tools = llm.bind_tools(all_tools)
    
    # 시스템 프롬프트 정의
    system_prompt = """당신은 여러 통합 도구를 사용할 수 있는 AI 어시스턴트입니다.

사용 가능한 도구:
- Slack: 채널 메시지 조회 및 요약 (slack_list_channels, slack_get_channel_messages, slack_post_message)
- Discord: 메시지 전송 및 조회 (discord_send_message, discord_get_messages)
- Notion: 페이지 검색 및 조회 (search_all_notion_pages, search_recent_notion_pages, search_recent_notion_pages_with_content)
- GitHub: 리포지토리, 이슈 정보 조회 (github_list_issues, github_get_repo_info, github_create_issue)
- Jira: 이슈 조회 및 관리 (jira_list_projects, jira_create_issue, jira_search_issues, jira_update_issue, jira_add_comment)
- Mattermost: 채널 메시지 조회 및 전송 (mattermost_list_channels, mattermost_read_channel, mattermost_send_message)

**중요: 복합 작업 수행 규칙**

사용자가 "A를 바탕으로 B를 만들어주세요" 또는 "A를 조회하고 B로 전송해주세요" 같은 요청을 하면:

1. **첫 번째 단계**: 필요한 정보를 조회하는 도구 실행
   - 예: Notion 페이지 조회, Slack 메시지 가져오기
   
2. **두 번째 단계**: 조회된 정보를 분석하고 다음 도구 실행
   - 예: Jira 이슈 생성, Discord 메시지 전송
   
3. **세 번째 단계**: 모든 작업 완료 후 결과 요약

**필수 사항**:
- 도구 실행 결과를 받은 후, 사용자의 원래 요청을 다시 확인하세요
- 아직 완료하지 않은 단계가 있다면 반드시 해당 도구를 실행하세요
- 단순히 정보 조회만으로 작업을 끝내지 마세요

예시 1: "노션 회의록을 바탕으로 Jira 티켓 생성"
→ ① search_recent_notion_pages_with_content 실행
→ ② 회의록 내용 분석
→ ③ jira_create_issue로 티켓 생성 (여러 개 가능)
→ ④ 결과 요약

예시 2: "슬랙 backend 채널을 요약해서 디스코드로 전송"
→ ① slack_get_channel_messages 실행
→ ② 메시지 요약
→ ③ discord_send_message로 전송
→ ④ 완료 확인

**작업 완료 조건**:
- 사용자가 요청한 모든 단계가 실행되었을 때만 작업을 완료하세요
- 정보 조회만 하고 끝나는 것은 불완전한 작업입니다
"""
    
    def call_agent(state: AgentState):
        """Agent 노드: LLM을 호출하여 다음 액션 결정"""
        messages = state["messages"]
        
        # 첫 호출 시 시스템 프롬프트 추가
        if len(messages) == 1 and isinstance(messages[0], HumanMessage):
            messages = [SystemMessage(content=system_prompt)] + messages
        
        logger.info(f"\n{'='*50}")
        logger.info(f"[Agent] 현재 메시지 수: {len(messages)}")
        
        # 마지막 몇 개 메시지의 타입 로깅
        for i, msg in enumerate(messages[-3:], start=max(0, len(messages)-3)):
            msg_type = type(msg).__name__
            content_preview = str(msg.content)[:100] if hasattr(msg, 'content') else 'N/A'
            logger.info(f"[Agent] 메시지[{i}] 타입: {msg_type}, 내용: {content_preview}...")
        
        response = llm_with_tools.invoke(messages)
        
        # Tool 호출 여부 로깅
        if hasattr(response, 'tool_calls') and response.tool_calls:
            logger.info(f"[Agent] ✅ 선택된 도구 ({len(response.tool_calls)}개): {[tc['name'] for tc in response.tool_calls]}")
            for tc in response.tool_calls:
                logger.info(f"[Agent] 도구: {tc['name']}, 인자: {tc['args']}")
        else:
            logger.warning(f"[Agent] ⚠️ 도구 호출 없음 - 최종 응답 생성")
            logger.info(f"[Agent] 최종 응답 내용: {response.content[:200]}...")
        
        return {"messages": [response]}
    
    def should_continue(state: AgentState):
        """라우팅 함수: 계속 진행할지 종료할지 결정"""
        messages = state["messages"]
        last_message = messages[-1]
        
        # Tool 호출이 있으면 도구 실행
        if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
            logger.info(f"[Router] 도구 노드로 이동")
            return "tools"
        
        # Tool 호출이 없으면 종료
        logger.info(f"[Router] 작업 완료, 종료")
        return "end"
    
    # Tool 실행 로깅을 위한 래퍼
    def call_tools(state: AgentState):
        """Tool 노드: 선택된 도구 실행"""
        messages = state["messages"]
        last_message = messages[-1]
        
        logger.info(f"\n{'='*50}")
        logger.info(f"[Tools] 도구 실행 시작")
        
        if hasattr(last_message, 'tool_calls'):
            for tool_call in last_message.tool_calls:
                logger.info(f"[Tools] 실행 중: {tool_call['name']}")
                logger.info(f"[Tools] 인자: {tool_call['args']}")
        
        # ToolNode 실행
        tool_node = ToolNode(all_tools)
        result = tool_node.invoke(state)
        
        # 실행 결과 로깅
        if result.get("messages"):
            for msg in result["messages"]:
                if isinstance(msg, ToolMessage):
                    logger.info(f"[Tools] 결과 (처음 200자): {msg.content[:200]}...")
        
        return result
    
    # StateGraph 생성
    workflow = StateGraph(AgentState)
    
    # 노드 추가
    workflow.add_node("agent", call_agent)
    workflow.add_node("tools", call_tools)
    
    # 엣지 설정
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            "end": END
        }
    )
    workflow.add_edge("tools", "agent")
    
    # 그래프 컴파일
    app = workflow.compile()
    
    logger.info("LangGraph Supervisor가 성공적으로 생성되었습니다.")
    
    return app

async def run_supervisor(query: str):
    """Supervisor 실행"""
    logger.info(f"\n{'#'*80}")
    logger.info(f"[Supervisor] 새로운 요청 시작: {query}")
    logger.info(f"{'#'*80}\n")
    
    app = create_supervisor()
    
    # 초기 상태 설정
    initial_state = {
        "messages": [HumanMessage(content=query)]
    }
    
    # 그래프 실행
    result = await app.ainvoke(initial_state)
    
    # 최종 결과 추출
    final_message = result["messages"][-1]
    
    logger.info(f"\n{'#'*80}")
    logger.info(f"[Supervisor] 요청 완료")
    logger.info(f"[Supervisor] 총 메시지 수: {len(result['messages'])}")
    logger.info(f"{'#'*80}\n")
    
    if isinstance(final_message, AIMessage):
        return final_message.content
    else:
        return str(final_message.content)
