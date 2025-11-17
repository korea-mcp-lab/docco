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
    execution_log: Annotated[list, operator.add]  # 🔥 operator.add 추가!
    original_request: str  # 원본 사용자 요청 저장
    max_iterations: int  # 최대 반복 횟수
    agent_execution_count: dict  # 각 에이전트의 실행 횟수 추적
    required_sequence: list  # 필수 실행 시퀀스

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
    
    # Supervisor LLM (라우팅 전용) - GPT-4o로 업그레이드
    supervisor_llm = ChatOpenAI(
        model="gpt-4o",  # 🔥 더 나은 판단을 위해 업그레이드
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
    
    # Supervisor 시스템 프롬프트 - 더 명확한 지침
    supervisor_prompt = f"""You are a Multi-Agent Supervisor. Route user requests to the appropriate agent.

**Available Agents:**

- **CommonAgent** (gpt-4o-mini): General conversation without tool execution
- **FetchAgent** (gpt-4o): Data retrieval (Slack, Discord, Notion, GitHub, Jira, Mattermost)
- **CreateAgent** (gpt-4o): Resource creation (Jira tickets, GitHub issues, Notion pages)
- **SendAgent** (gpt-4o-mini): Message sending (Slack, Discord, Mattermost)
- **AnalyzeAgent** (gpt-4o): Data analysis and summarization

**Task Execution Sequence (STRICTLY FOLLOW):**

For complex tasks like "Fetch Notion pages → Summarize → Send to Slack/Mattermost":
1. **FetchAgent** → Retrieve data (execute ONCE, then move to next)
2. **AnalyzeAgent** → Analyze/summarize (execute ONCE, then move to next)
3. **SendAgent** → Send messages (execute ONCE for ALL platforms, then FINISH)

**CRITICAL RULES:**

1. **Each agent should execute ONLY ONCE per task** unless explicitly required
2. **If SendAgent is asked to send to multiple platforms (e.g., Slack AND Mattermost), it MUST send to ALL in a SINGLE execution**
3. **After each agent completes, immediately move to the NEXT agent in sequence**
4. **FINISH when ALL steps in the sequence are complete**

**FINISH Conditions:**
- FetchAgent executed → data retrieved
- AnalyzeAgent executed → data analyzed
- SendAgent executed → messages sent to ALL requested platforms
- ALL requested tasks completed

**Response Format:** Return ONLY the agent name: CommonAgent, FetchAgent, CreateAgent, SendAgent, AnalyzeAgent, or FINISH
"""
    
    def supervisor_node(state: AgentState) -> AgentState:
        """Supervisor: 다음 에이전트 결정"""
        messages = state["messages"]
        execution_log = state.get("execution_log", [])
        original_request = state.get("original_request", "")
        max_iterations = state.get("max_iterations", 10)
        agent_execution_count = state.get("agent_execution_count", {})
        
        logger.info(f"\n{'='*80}")
        logger.info(f"[Supervisor] 라우팅 결정 중...")
        logger.info(f"[Supervisor] 원본 요청: {original_request[:100]}...")
        logger.info(f"[Supervisor] 현재 메시지 수: {len(messages)}")
        logger.info(f"[Supervisor] 실행 로그 전체: {[log['agent'] for log in execution_log]}")
        logger.info(f"[Supervisor] 에이전트별 실행 횟수: {agent_execution_count}")
        logger.info(f"[Supervisor] 총 반복 횟수: {len(execution_log)}/{max_iterations}")
        
        # 🔥 최대 반복 횟수 체크 (무한 루프 방지)
        if len(execution_log) >= max_iterations:
            logger.warning(f"[Supervisor] ⚠️ 최대 반복 횟수({max_iterations}) 도달 → 강제 FINISH")
            return {
                "next": "FINISH",
                "current_agent": "FINISH",
                "messages": [AIMessage(content=f"[System] 최대 반복 횟수 도달. 작업을 종료합니다.")],
                "execution_log": []
            }
        
        # 🔥 실행된 에이전트 목록 (중복 제거)
        executed_agents = list(set([log['agent'] for log in execution_log]))
        
        logger.info(f"[Supervisor] 실행 완료된 에이전트 (중복 제거): {executed_agents}")
        
        # 🔥 작업 시퀀스 파싱 (개선된 로직)
        required_sequence = []
        
        # 1. Fetch 필요 여부
        fetch_keywords = ["조회", "가져오", "검색", "찾아", "확인", "노션", "슬랙", "디스코드", 
                        "지라", "깃허브", "매터모스트", "이후", "이전", "최근", "작성된", "페이지"]
        needs_fetch = any(kw in original_request for kw in fetch_keywords)
        
        # 2. Analyze 필요 여부
        analyze_keywords = ["요약", "정리", "분석"]
        needs_analyze = any(kw in original_request for kw in analyze_keywords)
        
        # 3. Send 필요 여부
        send_keywords = ["전송", "보내", "알려"]
        needs_send = any(kw in original_request for kw in send_keywords)
        
        # 4. Create 필요 여부 (🔥 개선: Fetch와 독립적으로 판단)
        create_keywords = ["생성", "만들", "티켓", "이슈", "작성"]
        needs_create = any(kw in original_request for kw in create_keywords)
        
        # 🔥 특별 케이스: "지라 티켓 생성"은 반드시 CreateAgent 필요
        if "지라" in original_request and "티켓" in original_request:
            needs_create = True
            logger.info("[Supervisor] 지라 티켓 생성 감지 → CreateAgent 필수")
        
        # 시퀀스 구성 (순서 중요!)
        if needs_fetch:
            required_sequence.append("FetchAgent")
        if needs_analyze:
            required_sequence.append("AnalyzeAgent")
        if needs_send:
            required_sequence.append("SendAgent")
        if needs_create:
            required_sequence.append("CreateAgent")
        
        # 🔥 시퀀스가 비어있으면 일상 대화 → CommonAgent 실행
        if not required_sequence:
            logger.info(f"[Supervisor] 특수 작업 없음 → 일상 대화로 판단")
            
            # CommonAgent가 이미 실행되었으면 FINISH
            if "CommonAgent" in executed_agents:
                logger.info(f"[Supervisor] CommonAgent 실행 완료 → FINISH")
                return {
                    "next": "FINISH",
                    "current_agent": "FINISH",
                    "messages": [AIMessage(content=f"[Supervisor] 대화 완료 → FINISH")],
                    "execution_log": []
                }
            
            # CommonAgent 실행
            logger.info(f"[Supervisor] CommonAgent로 라우팅")
            new_count = agent_execution_count.copy()
            new_count["CommonAgent"] = new_count.get("CommonAgent", 0) + 1
            
            return {
                "next": "CommonAgent",
                "current_agent": "CommonAgent",
                "messages": [AIMessage(content=f"[Supervisor] 다음 에이전트: CommonAgent (실행 {new_count['CommonAgent']}회차)")],
                "agent_execution_count": new_count,
                "required_sequence": ["CommonAgent"],  # 🔥 CommonAgent를 시퀀스에 추가
                "execution_log": []
            }
        
        logger.info(f"[Supervisor] 필수 실행 시퀀스: {required_sequence}")
        logger.info(f"[Supervisor] 작업 감지 - Fetch:{needs_fetch}, Analyze:{needs_analyze}, Send:{needs_send}, Create:{needs_create}")
        
        # 🔥 모든 시퀀스 완료 체크
        all_complete = all(agent in executed_agents for agent in required_sequence)
        
        if all_complete:
            logger.info(f"[Supervisor] ✅ 모든 필수 작업 완료 → FINISH")
            return {
                "next": "FINISH",
                "current_agent": "FINISH",
                "messages": [AIMessage(content=f"[Supervisor] 모든 작업 완료 → FINISH")],
                "execution_log": []
            }
        
        # 🔥 시퀀스 기반 다음 에이전트 결정
        next_in_sequence = None
        for agent in required_sequence:
            if agent not in executed_agents:
                next_in_sequence = agent
                break
        
        # 🔥 각 에이전트당 최대 2회 실행 제한
        MAX_AGENT_EXECUTIONS = 2
        if next_in_sequence and agent_execution_count.get(next_in_sequence, 0) >= MAX_AGENT_EXECUTIONS:
            logger.warning(f"[Supervisor] ⚠️ {next_in_sequence} 최대 실행 횟수({MAX_AGENT_EXECUTIONS}) 초과")
            logger.warning(f"[Supervisor] {next_in_sequence}를 완료된 것으로 간주하고 다음 단계로 이동")
            
            # 시퀀스에서 다음 에이전트 찾기
            current_index = required_sequence.index(next_in_sequence)
            if current_index + 1 < len(required_sequence):
                # 다음 에이전트로 강제 이동
                next_in_sequence = required_sequence[current_index + 1]
                logger.info(f"[Supervisor] 다음 에이전트로 강제 이동: {next_in_sequence}")
            else:
                logger.info(f"[Supervisor] 시퀀스 종료 → FINISH")
                return {
                    "next": "FINISH",
                    "current_agent": "FINISH",
                    "messages": [AIMessage(content=f"[Supervisor] 시퀀스 완료 → FINISH")],
                    "execution_log": []
                }
        
        # 🔥 명확한 컨텍스트 제공
        completed_agents = [a for a in required_sequence if a in executed_agents]
        pending_agents = [a for a in required_sequence if a not in executed_agents]
        
        logger.info(f"[Supervisor] 완료: {completed_agents}, 미완료: {pending_agents}")
        
        # 마지막 결과 요약
        last_ai = [msg for msg in messages[-2:] if isinstance(msg, AIMessage) and not msg.content.startswith("[Supervisor]")]
        last_result = last_ai[-1].content[:200] if last_ai else "None"
        
        context = f"""**Original Request:** "{original_request}"

**Task Sequence:** {' → '.join(required_sequence)}

**Completed:** {completed_agents}
**Pending:** {pending_agents}

**Agent Execution Count:** {agent_execution_count}

**Last Result:** {last_result}

**Next Agent in Sequence:** {next_in_sequence if next_in_sequence else 'FINISH'}

⚠️ **You MUST select: {next_in_sequence if next_in_sequence else 'FINISH'}**"""
        
        routing_messages = [
            SystemMessage(content=supervisor_prompt),
            HumanMessage(content=context)
        ]
        
        response = supervisor_llm.invoke(routing_messages)
        next_agent = response.content.strip()
        
        logger.info(f"[Supervisor] LLM 선택: {next_agent}")
        
        # 🔥 강제 시퀀스 적용
        if next_in_sequence and next_agent != next_in_sequence and next_agent != "FINISH":
            logger.warning(f"[Supervisor] ⚠️ LLM 선택 무시, 시퀀스 우선: {next_agent} → {next_in_sequence}")
            next_agent = next_in_sequence
        
        # FINISH 검증
        if next_agent == "FINISH" and pending_agents:
            logger.warning(f"[Supervisor] ⚠️ 미완료 작업 존재! FINISH 무효화 → {pending_agents[0]}")
            next_agent = pending_agents[0]
        
        # 유효성 검사
        valid_agents = list(agents.keys()) + ["FINISH"]
        if next_agent not in valid_agents:
            logger.warning(f"[Supervisor] 잘못된 에이전트: {next_agent}, 시퀀스 첫 에이전트로 설정")
            next_agent = required_sequence[0] if required_sequence else "CommonAgent"
        
        logger.info(f"[Supervisor] 최종 선택: {next_agent}")
        
        # 에이전트 실행 횟수 업데이트
        new_count = agent_execution_count.copy()
        if next_agent != "FINISH":
            new_count[next_agent] = new_count.get(next_agent, 0) + 1
            logger.info(f"[Supervisor] {next_agent} 실행 횟수 증가: {new_count[next_agent]}")
        
        return {
            "next": next_agent,
            "current_agent": next_agent,
            "messages": [AIMessage(content=f"[Supervisor] 다음 에이전트: {next_agent} (실행 {new_count.get(next_agent, 0)}회차)")],
            "agent_execution_count": new_count,
            "required_sequence": required_sequence,
            "execution_log": []  # 빈 리스트 반환 (에이전트에서 추가됨)
        }
    
    def create_agent_node(agent_name: str):
        """특정 에이전트 노드 생성"""
        def agent_node(state: AgentState) -> AgentState:
            messages = state["messages"]
            agent_llm = agents[agent_name]
            tools = agent_tools[agent_name]
            execution_log = state.get("execution_log", [])
            task_result = state.get("task_result", {})
            original_request = state.get("original_request", "")
            
            logger.info(f"\n{'='*80}")
            logger.info(f"[{agent_name}] 작업 시작")
            logger.info(f"[{agent_name}] 모델: {get_agent_config(agent_name)['model']}")
            logger.info(f"[{agent_name}] 사용 가능한 도구: {len(tools)}개")
            logger.info(f"[{agent_name}] 현재까지 실행 로그: {[log['agent'] for log in execution_log]}")
            
            # 🔥 SendAgent 특별 처리: 복수 플랫폼 전송 명시 + 기본 채널 지정
            multi_platform_instruction = ""
            if agent_name == "SendAgent":
                platforms = []
                if "슬랙" in original_request or "slack" in original_request.lower():
                    platforms.append("Slack")
                if "매터모스트" in original_request or "mattermost" in original_request.lower():
                    platforms.append("Mattermost")
                if "디스코드" in original_request or "discord" in original_request.lower():
                    platforms.append("Discord")
                
                logger.info(f"[{agent_name}] 플랫폼 감지 결과: {platforms}")
                
                if len(platforms) >= 1:
                    logger.info(f"[{agent_name}] 🔥 전송 대상 플랫폼: {platforms}")
                    
                    # 기본 채널 지침 추가
                    multi_platform_instruction = f"\n\n⚠️ **MESSAGE SENDING INSTRUCTIONS:**\n\n"
                    
                    if len(platforms) >= 2:
                        multi_platform_instruction += f"**🚨 CRITICAL: You MUST send the message to ALL {len(platforms)} platforms in THIS execution:**\n"
                        for i, p in enumerate(platforms, 1):
                            multi_platform_instruction += f"{i}. {p}\n"
                        multi_platform_instruction += f"\n**Use multiple tool calls (one for EACH platform). ALL {len(platforms)} platforms must be completed NOW.**\n\n"
                    
                    multi_platform_instruction += "**Channel Selection Rules:**\n\n"
                    
                    if "Slack" in platforms:
                        multi_platform_instruction += """- **Slack:**
  * If channel explicitly mentioned → use `slack_send_message(channel_id="채널이름", message="...")`
  * If NO channel specified → use `slack_send_message(channel_id="", message="...")` ← EMPTY STRING
  * Tool auto-searches: "회의" → "전체" → "general"

"""
                    
                    if "Mattermost" in platforms:
                        multi_platform_instruction += """- **Mattermost:**
  * If channel explicitly mentioned → use `mattermost_send_message(channel_id="채널이름", message="...")`
  * If NO channel specified → use `mattermost_send_message(channel_id="", message="...")` ← EMPTY STRING
  * Tool auto-searches: "회의" → "전체" → "town-square" → "off-topic" → "general"

"""
                    
                    if "Discord" in platforms:
                        multi_platform_instruction += """- **Discord:**
  * Use `discord_send_webhook(message="...")`
  * Webhook URL is pre-configured (no channel selection needed)

"""
                    
                    multi_platform_instruction += f"""**MANDATORY ACTION:**
You MUST call ALL {len(platforms)} tools in THIS execution:
"""
                    for p in platforms:
                        if p == "Slack":
                            multi_platform_instruction += '- `slack_send_message(channel_id="", message="...")`\n'
                        elif p == "Mattermost":
                            multi_platform_instruction += '- `mattermost_send_message(channel_id="", message="...")`\n'
                        elif p == "Discord":
                            multi_platform_instruction += '- `discord_send_webhook(message="...")`\n'
                    
                    multi_platform_instruction += "\n⛔ DO NOT finish this execution until ALL platforms have been sent!\n"
            
            # 🔥 CreateAgent 특별 처리: Jira 티켓 생성 명시
            create_instruction = ""
            if agent_name == "CreateAgent":
                if "지라" in original_request or "jira" in original_request.lower():
                    logger.info(f"[{agent_name}] 🔥 Jira 티켓 생성 작업 감지")
                    
                    # 🔥 환경변수에서 실제 프로젝트 키 가져오기
                    jira_project_key = os.getenv("JIRA_PROJ_NAME", "PROJ")
                    jira_server = os.getenv("JIRA_SERVER", "")
                    
                    logger.info(f"[{agent_name}] Jira 설정 - 서버: {jira_server}, 프로젝트: {jira_project_key}")
                    
                    create_instruction = f"\n\n⚠️ **JIRA TICKET CREATION INSTRUCTIONS:**\n\n"
                    create_instruction += f"""**Task:** Create Jira tickets for **actionable development tasks** based on analyzed Notion pages.

**CRITICAL - Use Correct Project Key:**
- Project key: **"{jira_project_key}"**
- Server: {jira_server}

**🎯 Ticket Creation Strategy:**

1. **Break Down Into Development Tasks**
   - Analyze the content and identify **specific, actionable development tasks**
   - Each ticket should represent ONE clear task that can be assigned to a developer
   - Avoid creating vague summary tickets

2. **Task Identification Examples:**
   - "멀티 에이전트 시스템 전환" → Break into:
     * Task 1: "멀티 에이전트 아키텍처 설계 및 구조 정의"
     * Task 2: "Supervisor 에이전트 구현"
     * Task 3: "에이전트 간 통신 프로토콜 구현"
     * Task 4: "기존 싱글 에이전트 코드 마이그레이션"
   
   - "FastAPI 병합" → Break into:
     * Task 1: "FastAPI 라우터 구조 설계"
     * Task 2: "에이전트 시스템 API 엔드포인트 구현"
     * Task 3: "환경변수 통합 및 설정 파일 구성"
   
   - "문서 분류 시스템" → Break into:
     * Task 1: "문서 분류 알고리즘 구현"
     * Task 2: "분류 기준 DB 스키마 설계"
     * Task 3: "문서 자동 분류 API 개발"

3. **Ticket Format (Per Task):**
    ```
    Summary: [구체적인 기술 작업] (예: "Supervisor 에이전트 라우팅 로직 구현")
    
    Description:
    ## 목표
    - 이 작업의 구체적인 목표
    
    ## 작업 내용
    - [ ] 세부 작업 1
    - [ ] 세부 작업 2
    - [ ] 세부 작업 3
    
    ## 기술 스택
    - 사용할 기술/라이브러리
    
    ## 참고사항
    - 관련 문서 링크
    - 의존성 정보
    
    ## 완료 조건 (Definition of Done)
    - 구체적인 완료 기준
```

4. **Multiple Tickets Creation:**
    - If you identify **2 or more distinct development tasks**, create **MULTIPLE tickets**
    - Call `jira_create_issue()` multiple times (once for each task)
    - **Maximum 5 tickets** per execution (prioritize most important tasks)

**Mandatory Actions:**

**Step 1:** Analyze the content and extract development tasks
**Step 2:** For EACH identified task, call:
```python
jira_create_issue(
    project_key="{jira_project_key}",
    summary="[구체적인 기술 작업 제목]",
    description="## 목표\\n...\\n## 작업 내용\\n- [ ] ...\\n## 완료 조건\\n...",
    issue_type="Task"
)
```

**Example - Multiple Tickets:**
If analysis shows "멀티 에이전트 전환" + "API 통합" tasks:
1. Call jira_create_issue(summary="Supervisor 에이전트 라우팅 로직 구현", ...)
2. Call jira_create_issue(summary="에이전트 간 메시지 프로토콜 정의 및 구현", ...)
3. Call jira_create_issue(summary="FastAPI 라우터 구조 설계 및 구현", ...)

⛔ **DO NOT:**
- Create vague summary tickets like "최근 회의록 정리"
- Create tickets without specific technical tasks
- Put multiple unrelated tasks in one ticket

✅ **DO:**
- Create specific, actionable development tasks
- Use technical language in summary
- Include clear completion criteria
- Create multiple tickets if multiple tasks exist

⚠️ You MUST create at least ONE concrete development task ticket before finishing!
"""
            
            # 실행 로그 초기화
            current_log = {
                "agent": agent_name,
                "tools": [],
                "model": get_agent_config(agent_name)["model"]
            }
            
            # 🔥 개선된 메시지 정제 로직
            cleaned_messages = []
            i = 0
            while i < len(messages):
                msg = messages[i]
                
                # AIMessage with tool_calls인 경우
                if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                    # 다음 메시지들에서 대응하는 ToolMessage 찾기
                    tool_call_ids = {tc.get('id') for tc in msg.tool_calls if tc.get('id')}
                    found_tool_messages = []
                    j = i + 1
                    
                    # 연속된 ToolMessage 수집
                    while j < len(messages) and isinstance(messages[j], ToolMessage):
                        if messages[j].tool_call_id in tool_call_ids:
                            found_tool_messages.append(messages[j])
                            tool_call_ids.discard(messages[j].tool_call_id)
                        j += 1
                    
                    # 모든 tool_calls에 대응하는 ToolMessage가 있는 경우만 유지
                    if not tool_call_ids:  # 모든 tool_call_id가 매칭됨
                        cleaned_messages.append(msg)
                        cleaned_messages.extend(found_tool_messages)
                        i = j
                        continue
                    else:
                        # 일부 tool_calls에 대한 응답이 없음 → content만 추출
                        if msg.content:
                            logger.warning(f"[{agent_name}] 불완전한 tool_calls → content만 추출: {msg.content[:50]}...")
                            cleaned_messages.append(AIMessage(content=msg.content))
                        else:
                            logger.warning(f"[{agent_name}] content 없는 불완전한 tool_calls 메시지 제거")
                        i = j
                        continue
                
                # 고아 ToolMessage (이전에 tool_calls가 없는 경우)
                elif isinstance(msg, ToolMessage):
                    # 이전 메시지가 tool_calls를 가진 AIMessage인지 확인
                    if cleaned_messages and isinstance(cleaned_messages[-1], AIMessage) and \
                       hasattr(cleaned_messages[-1], 'tool_calls') and cleaned_messages[-1].tool_calls:
                        # 이미 처리됨 (위의 로직에서)
                        pass
                    else:
                        logger.warning(f"[{`agent_name}] 고아 ToolMessage 제거 (tool_call_id: {msg.tool_call_id})")
                    i += 1
                    continue
                
                # 일반 메시지 (HumanMessage, SystemMessage, AIMessage without tool_calls)
                else:
                    cleaned_messages.append(msg)
                    i += 1
            
            logger.info(f"[{agent_name}] 메시지 정제 완료: {len(messages)} → {len(cleaned_messages)}")
            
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
            
            if multi_platform_instruction:
                enhanced_description += multi_platform_instruction
            
            if create_instruction:
                enhanced_description += create_instruction
            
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
                    # ToolMessage는 완전히 제외
                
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
                
                # 🔥 도구 호출 파라미터 상세 로깅
                for idx, tc in enumerate(response.tool_calls, 1):
                    tool_name = tc.get('name', 'Unknown')
                    tool_args = tc.get('args', {})
                    logger.info(f"[{agent_name}] Tool {idx}/{len(response.tool_calls)}: {tool_name}")
                    logger.info(f"[{agent_name}]   - Arguments: {tool_args}")
                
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
                
                # 🔥 각 ToolMessage 내용 상세 로깅 및 에러 감지
                has_error = False
                for idx, tool_msg in enumerate(tool_messages, 1):
                    if isinstance(tool_msg, ToolMessage):
                        content = tool_msg.content
                        # 내용이 너무 길면 잘라서 표시
                        content_preview = content[:1000] if len(content) > 1000 else content
                        
                        logger.info(f"[{agent_name}] ═══ ToolMessage {idx}/{len(tool_messages)} ═══")
                        logger.info(f"[{agent_name}] Tool Call ID: {tool_msg.tool_call_id}")
                        logger.info(f"[{agent_name}] Content ({len(content)} chars):\n{content_preview}")
                        
                        if len(content) > 1000:
                            logger.info(f"[{agent_name}] ... (내용 생략, 총 {len(content)} chars)")
                        
                        # 🔥 에러 패턴 감지 (더 넓은 범위)
                        error_indicators = ["❌", "error", "fail", "실패", "오류", "exception", "invalid", "not found", "없습니다"]
                        content_lower = content.lower()
                        
                        if any(indicator in content_lower for indicator in error_indicators):
                            has_error = True
                            logger.error(f"[{agent_name}] 🚨 Tool 실행 에러 감지!")
                            logger.error(f"[{agent_name}] 에러 내용: {content}")
                
                if has_error:
                    logger.error(f"[{agent_name}] ⚠️ Tool 실행 중 에러가 발생했습니다. 위 로그를 확인하세요.")
                
                # Tool 실행 결과를 포함한 전체 메시지 구성
                all_messages = agent_messages + [response] + tool_messages
                
                # Tool 실행 결과를 바탕으로 최종 응답 생성
                final_response = agent_llm.invoke(all_messages)
                
                logger.info(f"[{agent_name}] 작업 완료")
                logger.info(f"[{agent_name}] 최종 응답 미리보기: {final_response.content[:200]}...")
                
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
        "original_request": query,
        "max_iterations": 10,  # 🔥 10으로 감소
        "agent_execution_count": {},  # 🔥 에이전트별 실행 횟수
        "required_sequence": []  # 🔥 필수 시퀀스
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
