import os
from typing import TypedDict, Annotated, Sequence, Literal
import operator
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from tool.tools import AGENT_TOOLS, get_agent_config, get_all_agent_names
import logging

logger = logging.getLogger(__name__)

# 에이전트 타입 정의
AgentType = Literal["CommonAgent", "FetchAgent", "CreateAgent", "SendAgent", "AnalyzeAgent", "FINISH"]

class AgentState(TypedDict):
    """Multi-Agent State"""
    messages: Annotated[Sequence[BaseMessage], operator.add]
    next: str
    current_agent: str
    task_result: dict  # 에이전트 간 데이터 전달용
    execution_log: list  # 실행된 에이전트와 도구 로그
    original_request: str  # 원본 사용자 요청 저장

def create_agent(agent_name: str):
    """특정 에이전트 생성"""
    config = get_agent_config(agent_name)
    
    llm = ChatOpenAI(
        model=config["model"],
        temperature=0.7 if agent_name == "AnalyzeAgent" else 0,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )
    
    tools = config["tools"]
    
    if tools:
        llm_with_tools = llm.bind_tools(tools)
        logger.info(f"[{agent_name}] 생성 완료 - 모델: {config['model']}, 도구: {len(tools)}개")
        return llm_with_tools, tools
    else:
        logger.info(f"[{agent_name}] 생성 완료 - 모델: {config['model']}, 도구 없음 (LLM only)")
        return llm, []

def create_supervisor():
    """Multi-Agent Supervisor 생성
    
    아키텍처:
    1. Supervisor가 사용자 요청을 분석하여 적절한 에이전트 선택
    2. CommonAgent: 일상 대화 및 간단한 응답 (GPT-4o-mini)
    3. FetchAgent: 데이터 조회 (GPT-4o)
    4. CreateAgent: 리소스 생성 (GPT-4o)
    5. SendAgent: 메시지 전송 (GPT-4o-mini)
    6. AnalyzeAgent: 분석 및 요약 (GPT-4o)
    7. 에이전트 간 협업을 통해 복합 작업 수행
    """
    
    # Supervisor LLM (라우팅 전용)
    supervisor_llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )
    
    # 각 에이전트 생성
    agents = {}
    agent_tools = {}
    
    for agent_name in get_all_agent_names():
        llm, tools = create_agent(agent_name)
        agents[agent_name] = llm
        agent_tools[agent_name] = tools
    
    logger.info(f"총 {len(agents)}개의 에이전트가 생성되었습니다: {list(agents.keys())}")
    
    # Supervisor 시스템 프롬프트
    supervisor_prompt = f"""당신은 Multi-Agent 시스템의 Supervisor입니다.
사용자의 요청을 분석하여 적절한 에이전트에게 작업을 할당합니다.

**사용 가능한 에이전트:**

1. **CommonAgent** (모델: gpt-4o-mini) ⭐ 최우선 고려
   - 역할: 일상 대화 및 간단한 질문 응답
   - 사용 시기: 도구 실행이 필요 없는 모든 경우
   - 예시: "안녕하세요", "고마워", "잘 지내?", "날씨 어때?", "시스템 설명해줘"
   - ⚠️ 중요: 작업 실행 요청이 아니면 CommonAgent를 사용하세요

2. **FetchAgent** (모델: gpt-4o)
   - 역할: 데이터 조회 및 검색
   - 사용 시기: Slack, Discord, Notion, GitHub, Jira, Mattermost에서 정보를 가져올 때
   - 예시: "Slack 메시지 가져오기", "Notion 페이지 검색", "GitHub 이슈 조회"

3. **CreateAgent** (모델: gpt-4o)
   - 역할: 리소스 생성 및 업데이트
   - 사용 시기: Jira 티켓, GitHub 이슈, Notion 페이지를 생성할 때
   - 예시: "Jira 티켓 생성", "GitHub 이슈 만들기", "Notion 페이지 작성"

4. **SendAgent** (모델: gpt-4o-mini)
   - 역할: 메시지 전송
   - 사용 시기: Slack, Discord, Mattermost에 메시지를 보낼 때
   - 예시: "Slack에 메시지 전송", "Discord로 알림 보내기"
   - ⚠️ 중요: "~로 전송", "~에 보내기" 등의 요청이 있으면 반드시 SendAgent 실행 필요

5. **AnalyzeAgent** (모델: gpt-4o)
   - 역할: 데이터 분석 및 요약
   - 사용 시기: 수집된 정보를 분석하거나 요약할 때
   - 예시: "메시지 요약", "데이터 분석", "인사이트 도출"

**라우팅 우선순위:**

1. 도구 실행이 필요 없는 경우 → **CommonAgent** (가장 우선)
   - 인사, 감사, 잡담
   - 시스템 설명 요청
   - 단순 질문

2. 도구 실행이 필요한 경우 → 적절한 전문 에이전트
   - 조회: FetchAgent
   - 생성: CreateAgent
   - 전송: SendAgent
   - 분석: AnalyzeAgent

**복합 작업 라우팅 (필수 순서):**
- "A를 조회하고 요약해서 B로 전송"
  1. FetchAgent (데이터 조회) ✓
  2. AnalyzeAgent (데이터 요약) ✓
  3. SendAgent (B로 전송) ✓ ← 반드시 실행!
  4. FINISH

- "A를 조회하고 B 티켓 생성"
  1. FetchAgent (데이터 조회) ✓
  2. CreateAgent (티켓 생성) ✓
  3. FINISH

⚠️ **FINISH 반환 조건 (매우 중요):**
사용자 요청을 단어별로 분석하여 모든 작업이 완료되었는지 확인:
- "조회" → FetchAgent 실행 확인
- "요약" → AnalyzeAgent 실행 확인
- "전송" / "보내기" → SendAgent 실행 확인 ← 특히 중요!
- "생성" / "만들기" → CreateAgent 실행 확인

**판단 알고리즘:**
1. 원본 요청에 "전송", "보내기", "보내줘" 포함?
   - YES → SendAgent 실행 여부 확인
     - SendAgent 미실행 → SendAgent 선택
     - SendAgent 실행됨 → FINISH
   - NO → 다른 작업 확인

2. 원본 요청에 "요약", "정리" 포함?
   - YES → AnalyzeAgent 실행 여부 확인
     - AnalyzeAgent 미실행 → AnalyzeAgent 선택
     - AnalyzeAgent 실행됨 → 다음 단계 확인

**응답 형식:**
다음 에이전트만 반환: CommonAgent, FetchAgent, CreateAgent, SendAgent, AnalyzeAgent, FINISH

⚠️ 절대 규칙: 사용자가 "전송"을 요청했는데 SendAgent가 실행되지 않았다면 FINISH 금지!
"""
    
    def supervisor_node(state: AgentState) -> AgentState:
        """Supervisor: 다음 에이전트 결정"""
        messages = state["messages"]
        execution_log = state.get("execution_log", [])
        original_request = state.get("original_request", "")
        
        logger.info(f"\n{'='*80}")
        logger.info(f"[Supervisor] 라우팅 결정 중...")
        logger.info(f"[Supervisor] 원본 요청: {original_request[:100]}...")
        logger.info(f"[Supervisor] 현재 메시지 수: {len(messages)}")
        logger.info(f"[Supervisor] 실행된 에이전트: {[log['agent'] for log in execution_log]}")
        
        # 실행된 에이전트 목록
        executed_agents = [log['agent'] for log in execution_log]
        
        # 실행 로그 요약
        execution_summary = "\n".join([
            f"  ✓ {log['agent']}: {', '.join(log.get('tools', [])) if log.get('tools') else 'LLM only'}"
            for log in execution_log
        ])
        
        # 필수 작업 체크
        requirements = []
        if any(keyword in original_request for keyword in ["조회", "가져오", "검색", "찾아"]):
            requirements.append(("FetchAgent", "데이터 조회"))
        if any(keyword in original_request for keyword in ["요약", "정리", "분석"]):
            requirements.append(("AnalyzeAgent", "데이터 요약/분석"))
        if any(keyword in original_request for keyword in ["전송", "보내", "send"]):
            requirements.append(("SendAgent", "메시지 전송"))
        if any(keyword in original_request for keyword in ["생성", "만들", "create"]):
            requirements.append(("CreateAgent", "리소스 생성"))
        
        requirements_text = "\n".join([
            f"  {'✓' if agent in executed_agents else '✗'} {agent}: {desc}"
            for agent, desc in requirements
        ])
        
        # 마지막 AI 메시지 내용 확인
        last_ai_messages = [msg for msg in messages[-3:] if isinstance(msg, AIMessage) and not msg.content.startswith("[Supervisor]")]
        last_content = last_ai_messages[-1].content[:300] if last_ai_messages else ""
        
        # 작업 컨텍스트 생성
        context = f"""**원본 사용자 요청:**
"{original_request}"

**필수 작업 체크리스트:**
{requirements_text if requirements_text else "(단순 대화 또는 질문)"}

**실행 완료된 에이전트:**
{execution_summary if execution_summary else "(아직 없음)"}

**최근 작업 결과:**
{last_content if last_content else "(없음)"}

**다음 작업 결정:**

1. 필수 작업 중 미완료된 작업이 있는가?
   - YES → 해당 에이전트 선택
   - NO → FINISH

2. 특별히 "전송", "보내기" 요청이 있었는가?
   - YES → SendAgent 실행됨? 
     - NO → SendAgent 선택 (가장 중요!)
     - YES → FINISH
   - NO → 다른 작업 확인

⚠️ 중요: 원본 요청에 "디스코드로 전송", "슬랙에 보내기" 등이 있다면
SendAgent가 실행될 때까지 FINISH 금지!

다음 에이전트를 선택하세요:
"""
        
        routing_messages = [
            SystemMessage(content=supervisor_prompt),
            HumanMessage(content=context)
        ]
        
        response = supervisor_llm.invoke(routing_messages)
        next_agent = response.content.strip()
        
        logger.info(f"[Supervisor] 선택된 다음 에이전트: {next_agent}")
        
        # 추가 검증: 전송 요청이 있는데 SendAgent가 실행 안 됐으면 강제 실행
        if any(keyword in original_request for keyword in ["전송", "보내", "send"]) and "SendAgent" not in executed_agents:
            if next_agent == "FINISH":
                logger.warning(f"[Supervisor] 전송 요청이 있으나 SendAgent 미실행! FINISH → SendAgent로 변경")
                next_agent = "SendAgent"
        
        # 유효성 검사
        valid_agents = list(agents.keys()) + ["FINISH"]
        if next_agent not in valid_agents:
            logger.warning(f"[Supervisor] 잘못된 에이전트: {next_agent}, CommonAgent로 기본 설정")
            next_agent = "CommonAgent"
        
        return {
            "next": next_agent,
            "current_agent": next_agent,
            "messages": [AIMessage(content=f"[Supervisor] 다음 에이전트: {next_agent}")]
        }
    
    def create_agent_node(agent_name: str):
        """특정 에이전트 노드 생성"""
        def agent_node(state: AgentState) -> AgentState:
            messages = state["messages"]
            agent_llm = agents[agent_name]
            tools = agent_tools[agent_name]
            execution_log = state.get("execution_log", [])
            task_result = state.get("task_result", {})
            
            logger.info(f"\n{'='*80}")
            logger.info(f"[{agent_name}] 작업 시작")
            logger.info(f"[{agent_name}] 모델: {get_agent_config(agent_name)['model']}")
            logger.info(f"[{agent_name}] 사용 가능한 도구: {len(tools)}개")
            logger.info(f"[{agent_name}] 이전 작업 결과 키: {list(task_result.keys())}")
            
            # 실행 로그 초기화
            current_log = {
                "agent": agent_name,
                "tools": [],
                "model": get_agent_config(agent_name)["model"]
            }
            
            # 메시지 정제: tool_calls가 있는데 응답이 없는 메시지 제거
            cleaned_messages = []
            
            for i, msg in enumerate(messages):
                # AIMessage with tool_calls인 경우
                if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                    # 다음 메시지가 ToolMessage인지 확인
                    if i + 1 < len(messages) and isinstance(messages[i + 1], ToolMessage):
                        cleaned_messages.append(msg)
                    else:
                        # tool_calls가 있지만 응답이 없으면, tool_calls 제거한 버전으로 변환
                        if msg.content:
                            logger.warning(f"[{agent_name}] tool_calls 없는 응답으로 변환: {msg.content[:50] if msg.content else '(empty)'}...")
                            cleaned_messages.append(AIMessage(content=msg.content))
                        else:
                            logger.warning(f"[{agent_name}] content 없는 tool_calls 메시지 건너뜀")
                elif isinstance(msg, ToolMessage):
                    # 이전 메시지에 tool_calls가 있었다면 추가
                    if cleaned_messages and isinstance(cleaned_messages[-1], AIMessage) and hasattr(cleaned_messages[-1], 'tool_calls') and cleaned_messages[-1].tool_calls:
                        cleaned_messages.append(msg)
                    else:
                        # 고아 ToolMessage는 제거
                        logger.warning(f"[{agent_name}] 고아 ToolMessage 제거")
                else:
                    cleaned_messages.append(msg)
            
            # 이전 에이전트의 작업 결과를 컨텍스트로 추가
            context_from_previous = ""
            if task_result:
                context_from_previous = "\n\n**이전 에이전트 작업 결과:**\n"
                for key, value in task_result.items():
                    # 너무 긴 내용은 잘라서 표시
                    value_str = str(value)
                    if len(value_str) > 2000:
                        value_str = value_str[:2000] + "... (내용 생략)"
                    context_from_previous += f"\n- {key}:\n{value_str}\n"
            
            # 에이전트 시스템 프롬프트에 컨텍스트 추가
            base_description = get_agent_config(agent_name)["description"]
            enhanced_description = base_description
            
            if context_from_previous:
                enhanced_description += context_from_previous
                enhanced_description += "\n⚠️ 위의 작업 결과를 활용하여 현재 작업을 수행하세요."
            
            agent_messages = [
                SystemMessage(content=enhanced_description)
            ] + cleaned_messages
            
            # CommonAgent와 AnalyzeAgent는 도구 없이 LLM만 사용
            if agent_name in ["CommonAgent", "AnalyzeAgent"]:
                # 도구 없는 에이전트는 HumanMessage, AIMessage(content만), SystemMessage만 유지
                filtered_messages = []
                for msg in agent_messages:
                    if isinstance(msg, (HumanMessage, SystemMessage)):
                        filtered_messages.append(msg)
                    elif isinstance(msg, AIMessage):
                        # tool_calls가 있는 경우 content만 추출
                        if hasattr(msg, 'tool_calls') and msg.tool_calls:
                            if msg.content:
                                filtered_messages.append(AIMessage(content=msg.content))
                        else:
                            filtered_messages.append(msg)
                
                logger.info(f"[{agent_name}] 필터링된 메시지 수: {len(filtered_messages)} (원본: {len(agent_messages)})")
                response = agent_llm.invoke(filtered_messages)
                logger.info(f"[{agent_name}] {'대화' if agent_name == 'CommonAgent' else '분석'} 완료")
                
                # 실행 로그 업데이트
                execution_log.append(current_log)
                
                # AnalyzeAgent의 경우 분석 결과를 task_result에 저장
                new_task_result = {}
                if agent_name == "AnalyzeAgent":
                    new_task_result[f"{agent_name}_result"] = response.content
                    logger.info(f"[{agent_name}] 분석 결과를 task_result에 저장")
                
                return {
                    "messages": [response],
                    "execution_log": [current_log],
                    "task_result": new_task_result
                }
            
            # 다른 에이전트는 도구 사용
            response = agent_llm.invoke(agent_messages)
            
            # Tool 호출 여부 확인
            if hasattr(response, 'tool_calls') and response.tool_calls:
                tool_names = [tc['name'] for tc in response.tool_calls]
                logger.info(f"[{agent_name}] 도구 호출 ({len(response.tool_calls)}개): {tool_names}")
                
                # 실행 로그에 도구 추가
                current_log["tools"] = tool_names
                
                # Tool 실행을 위한 메시지 구성
                tool_invoke_messages = agent_messages + [response]
                
                # Tool 실행
                tool_node = ToolNode(tools)
                tool_result = tool_node.invoke({"messages": tool_invoke_messages})
                
                # Tool 실행 결과 로깅
                tool_messages = tool_result.get("messages", [])
                logger.info(f"[{agent_name}] Tool 실행 완료, 결과 메시지 수: {len(tool_messages)}")
                
                # Tool 실행 결과를 포함한 전체 메시지 구성
                all_messages = agent_messages + [response] + tool_messages
                
                # Tool 실행 결과를 바탕으로 최종 응답 생성
                final_response = agent_llm.invoke(all_messages)
                
                logger.info(f"[{agent_name}] 작업 완료")
                
                # 실행 로그 업데이트
                execution_log.append(current_log)
                
                # Tool 실행 결과를 task_result에 저장
                new_task_result = {}
                
                # FetchAgent의 경우 조회 결과를 저장
                if agent_name == "FetchAgent":
                    # ToolMessage에서 실제 데이터 추출
                    fetch_data = []
                    for tool_msg in tool_messages:
                        if isinstance(tool_msg, ToolMessage):
                            fetch_data.append(tool_msg.content)
                    
                    if fetch_data:
                        new_task_result["FetchAgent_data"] = "\n\n".join(fetch_data)
                        logger.info(f"[{agent_name}] 조회 결과를 task_result에 저장 (크기: {len(new_task_result['FetchAgent_data'])} chars)")
                
                # SendAgent의 경우 전송 결과를 저장
                elif agent_name == "SendAgent":
                    new_task_result[f"{agent_name}_result"] = final_response.content
                    logger.info(f"[{agent_name}] 전송 결과를 task_result에 저장")
                
                # CreateAgent의 경우 생성 결과를 저장
                elif agent_name == "CreateAgent":
                    new_task_result[f"{agent_name}_result"] = final_response.content
                    logger.info(f"[{agent_name}] 생성 결과를 task_result에 저장")
                
                # 모든 메시지 반환
                return {
                    "messages": [response] + tool_messages + [final_response],
                    "execution_log": [current_log],
                    "task_result": new_task_result
                }
            else:
                logger.info(f"[{agent_name}] 도구 호출 없음 - 직접 응답")
                
                # 실행 로그 업데이트
                execution_log.append(current_log)
                
                return {
                    "messages": [response],
                    "execution_log": [current_log]
                }
        
        return agent_node
    
    def should_continue(state: AgentState) -> str:
        """라우팅: 계속 진행 또는 종료"""
        next_agent = state.get("next", "")
        
        if next_agent == "FINISH" or next_agent == "END":
            logger.info(f"[Router] 작업 완료 → 종료")
            return "end"
        
        logger.info(f"[Router] 다음 에이전트로 이동: {next_agent}")
        return next_agent
    
    # StateGraph 생성
    workflow = StateGraph(AgentState)
    
    # Supervisor 노드 추가
    workflow.add_node("supervisor", supervisor_node)
    
    # 각 에이전트 노드 추가
    for agent_name in agents.keys():
        workflow.add_node(agent_name, create_agent_node(agent_name))
    
    # 엣지 설정
    workflow.set_entry_point("supervisor")
    
    # 각 에이전트에서 supervisor로 돌아가기
    for agent_name in agents.keys():
        workflow.add_edge(agent_name, "supervisor")
    
    # Supervisor에서 조건부 라우팅
    workflow.add_conditional_edges(
        "supervisor",
        should_continue,
        {
            **{agent_name: agent_name for agent_name in agents.keys()},
            "end": END
        }
    )
    
    # 그래프 컴파일
    app = workflow.compile()
    
    logger.info("Multi-Agent Supervisor가 성공적으로 생성되었습니다.")
    
    return app

async def run_supervisor(query: str):
    """Multi-Agent Supervisor 실행"""
    logger.info(f"\n{'#'*80}")
    logger.info(f"[Multi-Agent System] 새로운 요청 시작")
    logger.info(f"[Query] {query}")
    logger.info(f"{'#'*80}\n")
    
    app = create_supervisor()
    
    # 초기 상태 설정
    initial_state = {
        "messages": [HumanMessage(content=query)],
        "next": "",
        "current_agent": "",
        "task_result": {},
        "execution_log": [],
        "original_request": query  # 원본 요청 저장
    }
    
    # 그래프 실행
    result = await app.ainvoke(initial_state)
    
    # 최종 결과 추출
    final_messages = result["messages"]
    execution_log = result.get("execution_log", [])
    
    # AI 메시지만 필터링하여 최종 응답 생성
    ai_messages = [msg for msg in final_messages if isinstance(msg, AIMessage) and not msg.content.startswith("[Supervisor]")]
    
    # 실행 요약 생성
    execution_summary = "\n\n---\n**실행 요약:**\n"
    for i, log in enumerate(execution_log, 1):
        agent_name = log['agent']
        model = log['model']
        tools = log.get('tools', [])
        
        execution_summary += f"\n{i}. **{agent_name}** (모델: {model})"
        if tools:
            execution_summary += f"\n   - 사용된 도구: {', '.join(tools)}"
        else:
            execution_summary += f"\n   - LLM만 사용 (도구 없음)"
    
    logger.info(f"\n{'#'*80}")
    logger.info(f"[Multi-Agent System] 작업 완료")
    logger.info(f"[Stats] 총 메시지: {len(final_messages)}, AI 응답: {len(ai_messages)}, 에이전트 실행: {len(execution_log)}")
    logger.info(f"[Executed Agents] {[log['agent'] for log in execution_log]}")
    logger.info(f"{'#'*80}\n")
    
    if ai_messages:
        # 마지막 AI 메시지 + 실행 요약 반환
        final_response = ai_messages[-1].content
        return final_response + execution_summary
    else:
        return "작업이 완료되었습니다." + execution_summary
