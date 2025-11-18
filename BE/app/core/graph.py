import asyncio
import operator
import logging

from pydantic import BaseModel
from typing import List, Dict, Any, TypedDict, Optional, Sequence, Literal
from typing import TypedDict, Annotated, List, Dict, Any

from langgraph.prebuilt import create_react_agent, ToolNode
from langgraph.graph import StateGraph, MessagesState, END
from langgraph.checkpoint.memory import MemorySaver

from langchain_openai import ChatOpenAI
from langchain_core.outputs import llm_result
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
from langchain_core.tools import tool
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableConfig

from app.core.config import settings
from app.models.tokens import TokenSource
from app.core.agents.sync_agent import sync_notion_to_database
from app.core.agents.rag_agent import rag_agent_tool
from app.core.agents.multi_agent_tools import AGENT_TOOLS, get_agent_config, get_all_agent_names

logger = logging.getLogger(__name__)

class CountFiveResponse(BaseModel):
    hasFive: bool
    count: int

class AgentConfig(BaseModel):
    messages: List[BaseMessage]
    thread_id: int
    user_id: int
    team_id: int
    api_tokens: Dict[TokenSource, str]
    use_multi_agent: bool = False  # Multi-Agent 모드 활성화 플래그

# Multi-Agent State 정의
AgentType = Literal["CommonAgent", "FetchAgent", "CreateAgent", "SendAgent", "AnalyzeAgent", "SyncAgent", "FINISH"]

class MultiAgentState(TypedDict):
    """Multi-Agent State"""
    messages: Annotated[Sequence[BaseMessage], operator.add]
    next: str
    current_agent: str
    task_result: dict
    execution_log: Annotated[list, operator.add]
    original_request: str
    max_iterations: int
    agent_execution_count: dict
    required_sequence: list

@tool
async def count_five(user_question: str, config: RunnableConfig) -> CountFiveResponse:
    """
    Only if user asks for it, counts the number of occurrences of the digit '5' in a user's input.

    This tool analyzes a given string and determines:
    - Whether the digit '5' exists in the input (`hasFive`)
    - How many times it appears (`count`)
    """
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_API_BASE,
        temperature=0
    )
    
    count_five_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            """
            You are a helpful assistant that counts the number of occurrences of the digit '5'.
            Analyze the given text and return ONLY a number representing how many times the digit '5' appears.
            Return just the number, nothing else.
            """
        ),
        (
            "user",
            "Count the digit '5' in this text: {user_question}"
        ),
    ])
    
    count_five_chain = count_five_prompt | llm | StrOutputParser()
    
    # chain 실행하여 결과 얻기
    result = await count_five_chain.ainvoke({"user_question": user_question})
    
    # 결과 파싱
    try:
        count = int(result.strip())
        has_five = count > 0
    except ValueError:
        # LLM이 숫자를 반환하지 않은 경우 직접 카운트
        count = user_question.count('5')
        has_five = count > 0

    # CountFiveResponse 형태로 리턴
    return {"hasFive": has_five, "count": count}


class SuperVisor:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE,
            temperature=0,
            streaming=True
        )

        self.checkpointer = MemorySaver()

        # 기존 Single-Agent 도구
        self.tools = [
            count_five,
            sync_notion_to_database,
            rag_agent_tool
        ]
        
        # 기존 Single-Agent
        self.agent = create_react_agent(
            model=self.llm,
            tools=self.tools,
            prompt="Use the tools provided to you to answer the user's question. Answer in Korean.",
            checkpointer=self.checkpointer,
        )
        
        # Multi-Agent 시스템 (필요시 초기화)
        self.multi_agent_graph = None
    
    def _create_multi_agent_graph(self, runtime_config: dict):
        """Multi-Agent Supervisor 그래프 생성 (config 기반)"""
        
        # Runtime config에서 필요한 정보 추출
        configurable = runtime_config.get("configurable", {})
        api_tokens = configurable.get("api_tokens", {})
        
        logger.info(f"[Multi-Agent] 그래프 생성 시작")
        
        # Supervisor LLM (라우팅 전용)
        supervisor_llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE
        )
        
        # 각 에이전트별 LLM 생성
        agents = {}
        agent_tools = {}
        
        for agent_name in get_all_agent_names():
            config = get_agent_config(agent_name)
            
            llm = ChatOpenAI(
                model=config["model"],
                temperature=0.7 if agent_name == "AnalyzeAgent" else 0,
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_API_BASE
            )
            
            tools = config["tools"]
            
            if tools:
                llm_with_tools = llm.bind_tools(tools)
                agents[agent_name] = llm_with_tools
                agent_tools[agent_name] = tools
                logger.info(f"[{agent_name}] 생성 완료 - 모델: {config['model']}, 도구: {len(tools)}개")
            else:
                agents[agent_name] = llm
                agent_tools[agent_name] = []
                logger.info(f"[{agent_name}] 생성 완료 - 모델: {config['model']}, 도구 없음")
        
        # Supervisor 시스템 프롬프트
        supervisor_prompt = f"""You are a Multi-Agent Supervisor. Route user requests to the appropriate agent.

**Available Agents:**

- **CommonAgent** (gpt-4o-mini): General conversation without tool execution
- **FetchAgent** (gpt-4o): Data retrieval (RAG search from Pinecone)
- **CreateAgent** (gpt-4o): Resource creation (Jira, GitHub, Notion)
- **SendAgent** (gpt-4o-mini): Message sending (Slack, Discord, Mattermost)
- **AnalyzeAgent** (gpt-4o): Data analysis and summarization
- **SyncAgent** (gpt-4o): Notion sync to MySQL + Pinecone

**Task Execution Sequence (STRICTLY FOLLOW):**

For complex tasks:
1. **SyncAgent** (if sync needed) → Synchronize Notion data
2. **FetchAgent** (if data needed) → Retrieve data (execute ONCE, then move to next)
3. **AnalyzeAgent** (if analysis needed) → Analyze/summarize (execute ONCE, then move to next)
4. **SendAgent** (if sending needed) → Send messages (execute ONCE for ALL platforms, then FINISH)
5. **CreateAgent** (if creation needed) → Create resources

**CRITICAL RULES:**

1. **Each agent should execute ONLY ONCE per task** unless explicitly required
2. **After each agent completes, immediately move to the NEXT agent in sequence**
3. **FINISH when ALL steps in the sequence are complete**

**FINISH Conditions:**
- All requested tasks completed
- No more agents in sequence

**Response Format:** Return ONLY the agent name: CommonAgent, FetchAgent, CreateAgent, SendAgent, AnalyzeAgent, SyncAgent, or FINISH
"""
        
        def supervisor_node(state: MultiAgentState) -> MultiAgentState:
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
            logger.info(f"[Supervisor] 실행 로그: {[log['agent'] for log in execution_log]}")
            logger.info(f"[Supervisor] 에이전트별 실행 횟수: {agent_execution_count}")
            
            # 최대 반복 횟수 체크
            if len(execution_log) >= max_iterations:
                logger.warning(f"[Supervisor] ⚠️ 최대 반복 횟수({max_iterations}) 도달 → 강제 FINISH")
                return {
                    "next": "FINISH",
                    "current_agent": "FINISH",
                    "messages": [AIMessage(content=f"[System] 최대 반복 횟수 도달. 작업을 종료합니다.")],
                    "execution_log": []
                }
            
            # 실행된 에이전트 목록
            executed_agents = list(set([log['agent'] for log in execution_log]))
            logger.info(f"[Supervisor] 실행 완료된 에이전트: {executed_agents}")
            
            # 작업 시퀀스 파싱
            required_sequence = []
            
            # Sync 필요 여부
            sync_keywords = ["동기화", "sync", "업데이트"]
            needs_sync = any(kw in original_request for kw in sync_keywords)
            
            # Fetch 필요 여부
            fetch_keywords = ["조회", "가져오", "검색", "찾아", "확인", "문서", "페이지"]
            needs_fetch = any(kw in original_request for kw in fetch_keywords)
            
            # Analyze 필요 여부
            analyze_keywords = ["요약", "정리", "분석"]
            needs_analyze = any(kw in original_request for kw in analyze_keywords)
            
            # Send 필요 여부
            send_keywords = ["전송", "보내", "알려"]
            needs_send = any(kw in original_request for kw in send_keywords)
            
            # Create 필요 여부
            create_keywords = ["생성", "만들", "티켓", "이슈", "작성"]
            needs_create = any(kw in original_request for kw in create_keywords)
            
            # 시퀀스 구성
            if needs_sync:
                required_sequence.append("SyncAgent")
            if needs_fetch:
                required_sequence.append("FetchAgent")
            if needs_analyze:
                required_sequence.append("AnalyzeAgent")
            if needs_send:
                required_sequence.append("SendAgent")
            if needs_create:
                required_sequence.append("CreateAgent")
            
            # 시퀀스가 비어있으면 CommonAgent
            if not required_sequence:
                logger.info(f"[Supervisor] 특수 작업 없음 → 일상 대화로 판단")
                
                if "CommonAgent" in executed_agents:
                    logger.info(f"[Supervisor] CommonAgent 실행 완료 → FINISH")
                    return {
                        "next": "FINISH",
                        "current_agent": "FINISH",
                        "messages": [AIMessage(content=f"[Supervisor] 대화 완료 → FINISH")],
                        "execution_log": []
                    }
                
                new_count = agent_execution_count.copy()
                new_count["CommonAgent"] = new_count.get("CommonAgent", 0) + 1
                
                return {
                    "next": "CommonAgent",
                    "current_agent": "CommonAgent",
                    "messages": [AIMessage(content=f"[Supervisor] 다음 에이전트: CommonAgent")],
                    "agent_execution_count": new_count,
                    "required_sequence": ["CommonAgent"],
                    "execution_log": []
                }
            
            logger.info(f"[Supervisor] 필수 실행 시퀀스: {required_sequence}")
            
            # 모든 시퀀스 완료 체크
            all_complete = all(agent in executed_agents for agent in required_sequence)
            
            if all_complete:
                logger.info(f"[Supervisor] ✅ 모든 필수 작업 완료 → FINISH")
                return {
                    "next": "FINISH",
                    "current_agent": "FINISH",
                    "messages": [AIMessage(content=f"[Supervisor] 모든 작업 완료 → FINISH")],
                    "execution_log": []
                }
            
            # 시퀀스 기반 다음 에이전트 결정
            next_in_sequence = None
            for agent in required_sequence:
                if agent not in executed_agents:
                    next_in_sequence = agent
                    break
            
            # 각 에이전트당 최대 2회 실행 제한
            MAX_AGENT_EXECUTIONS = 2
            if next_in_sequence and agent_execution_count.get(next_in_sequence, 0) >= MAX_AGENT_EXECUTIONS:
                logger.warning(f"[Supervisor] ⚠️ {next_in_sequence} 최대 실행 횟수 초과")
                current_index = required_sequence.index(next_in_sequence)
                if current_index + 1 < len(required_sequence):
                    next_in_sequence = required_sequence[current_index + 1]
                    logger.info(f"[Supervisor] 다음 에이전트로 강제 이동: {next_in_sequence}")
                else:
                    return {
                        "next": "FINISH",
                        "current_agent": "FINISH",
                        "messages": [AIMessage(content=f"[Supervisor] 시퀀스 완료 → FINISH")],
                        "execution_log": []
                    }
            
            logger.info(f"[Supervisor] 최종 선택: {next_in_sequence}")
            
            # 에이전트 실행 횟수 업데이트
            new_count = agent_execution_count.copy()
            if next_in_sequence != "FINISH":
                new_count[next_in_sequence] = new_count.get(next_in_sequence, 0) + 1
            
            return {
                "next": next_in_sequence,
                "current_agent": next_in_sequence,
                "messages": [AIMessage(content=f"[Supervisor] 다음 에이전트: {next_in_sequence}")],
                "agent_execution_count": new_count,
                "required_sequence": required_sequence,
                "execution_log": []
            }
        
        def create_agent_node(agent_name: str):
            """특정 에이전트 노드 생성"""
            def agent_node(state: MultiAgentState) -> MultiAgentState:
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
                
                # 실행 로그 초기화
                current_log = {
                    "agent": agent_name,
                    "tools": [],
                    "model": get_agent_config(agent_name)["model"]
                }
                
                # 메시지 정제 (tool_calls/ToolMessage 쌍 검증)
                cleaned_messages = []
                i = 0
                while i < len(messages):
                    msg = messages[i]
                    
                    if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                        tool_call_ids = {tc.get('id') for tc in msg.tool_calls if tc.get('id')}
                        found_tool_messages = []
                        j = i + 1
                        
                        while j < len(messages) and isinstance(messages[j], ToolMessage):
                            if messages[j].tool_call_id in tool_call_ids:
                                found_tool_messages.append(messages[j])
                                tool_call_ids.discard(messages[j].tool_call_id)
                            j += 1
                        
                        if not tool_call_ids:
                            cleaned_messages.append(msg)
                            cleaned_messages.extend(found_tool_messages)
                            i = j
                            continue
                        else:
                            if msg.content:
                                cleaned_messages.append(AIMessage(content=msg.content))
                            i = j
                            continue
                    
                    elif isinstance(msg, ToolMessage):
                        i += 1
                        continue
                    
                    else:
                        cleaned_messages.append(msg)
                        i += 1
                
                logger.info(f"[{agent_name}] 메시지 정제 완료: {len(messages)} → {len(cleaned_messages)}")
                
                # 이전 에이전트 결과를 컨텍스트로 추가
                context_from_previous = ""
                if task_result:
                    context_from_previous = "\n\n**이전 에이전트 작업 결과:**\n"
                    for key, value in task_result.items():
                        value_str = str(value)
                        if len(value_str) > 2000:
                            value_str = value_str[:2000] + "... (내용 생략)"
                        context_from_previous += f"\n- {key}:\n{value_str}\n"
                
                # 에이전트 시스템 프롬프트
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
                    filtered_messages = []
                    for msg in agent_messages:
                        if isinstance(msg, (HumanMessage, SystemMessage)):
                            filtered_messages.append(msg)
                        elif isinstance(msg, AIMessage):
                            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                                if msg.content:
                                    filtered_messages.append(AIMessage(content=msg.content))
                            else:
                                filtered_messages.append(msg)
                    
                    response = agent_llm.invoke(filtered_messages)
                    logger.info(f"[{agent_name}] {'대화' if agent_name == 'CommonAgent' else '분석'} 완료")
                    
                    execution_log.append(current_log)
                    
                    new_task_result = {}
                    if agent_name == "AnalyzeAgent":
                        new_task_result[f"{agent_name}_result"] = response.content
                    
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
                    
                    current_log["tools"] = tool_names
                    
                    tool_invoke_messages = agent_messages + [response]
                    tool_node = ToolNode(tools)
                    tool_result = tool_node.invoke({"messages": tool_invoke_messages})
                    
                    tool_messages = tool_result.get("messages", [])
                    logger.info(f"[{agent_name}] Tool 실행 완료, 결과 메시지 수: {len(tool_messages)}")
                    
                    all_messages = agent_messages + [response] + tool_messages
                    final_response = agent_llm.invoke(all_messages)
                    
                    logger.info(f"[{agent_name}] 작업 완료")
                    
                    execution_log.append(current_log)
                    
                    new_task_result = {}
                    if agent_name == "FetchAgent":
                        fetch_data = []
                        for tool_msg in tool_messages:
                            if isinstance(tool_msg, ToolMessage):
                                fetch_data.append(tool_msg.content)
                        
                        if fetch_data:
                            new_task_result["FetchAgent_data"] = "\n\n".join(fetch_data)
                    
                    elif agent_name in ["SendAgent", "CreateAgent", "SyncAgent"]:
                        new_task_result[f"{agent_name}_result"] = final_response.content
                    
                    return {
                        "messages": [response] + tool_messages + [final_response],
                        "execution_log": [current_log],
                        "task_result": new_task_result
                    }
                else:
                    logger.info(f"[{agent_name}] 도구 호출 없음 - 직접 응답")
                    execution_log.append(current_log)
                    
                    return {
                        "messages": [response],
                        "execution_log": [current_log]
                    }
            
            return agent_node
        
        def should_continue(state: MultiAgentState) -> str:
            """라우팅: 계속 진행 또는 종료"""
            next_agent = state.get("next", "")
            
            if next_agent == "FINISH" or next_agent == "END":
                logger.info(f"[Router] 작업 완료 → 종료")
                return "end"
            
            logger.info(f"[Router] 다음 에이전트로 이동: {next_agent}")
            return next_agent
        
        # StateGraph 생성
        workflow = StateGraph(MultiAgentState)
        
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
        
        logger.info("Multi-Agent Supervisor 그래프 생성 완료")
        
        return app
        
    async def astream(self, config: AgentConfig):
        """Agent 스트리밍 실행 (Single-Agent 또는 Multi-Agent)"""
        
        run_config = {
            "configurable": {
                "thread_id": config.thread_id, 
                "user_id": config.user_id,
                "team_id": config.team_id,
                "api_tokens": config.api_tokens
            }
        }
        
        # Multi-Agent 모드 체크
        if config.use_multi_agent:
            logger.info("[SuperVisor] Multi-Agent 모드로 실행")
            
            # Multi-Agent 그래프 생성 (runtime config 전달)
            multi_agent_graph = self._create_multi_agent_graph(run_config)
            
            # 초기 상태 설정
            user_message = config.messages[-1].content if config.messages else ""
            initial_state = {
                "messages": config.messages,
                "next": "",
                "current_agent": "",
                "task_result": {},
                "execution_log": [],
                "original_request": user_message,
                "max_iterations": 10,
                "agent_execution_count": {},
                "required_sequence": []
            }
            
            # Multi-Agent 그래프 실행 (stream_mode="updates")
            last_node_name = None
            
            async for chunk in multi_agent_graph.astream(initial_state, run_config, stream_mode="updates"):
                # chunk는 {node_name: node_output} 형태
                for node_name, node_output in chunk.items():
                    logger.info(f"[Multi-Agent Stream] Node: {node_name}")
                    
                    # 노드에서 반환된 메시지 추출
                    messages = node_output.get("messages", [])
                    
                    for message in messages:
                        # Supervisor 메시지는 스킵 (내부 제어용)
                        if isinstance(message, AIMessage) and message.content.startswith("[Supervisor]"):
                            continue
                        
                        yield message
                    
                    last_node_name = node_name
            
            logger.info(f"[Multi-Agent] 작업 완료 (마지막 노드: {last_node_name})")
        
        else:
            # Single-Agent 모드 (기존 로직)
            logger.info("[SuperVisor] Single-Agent 모드로 실행")
            
            input_data = {
                "messages": config.messages,
            }

            last_message_count: Optional[int] = None

            async for chunk in self.agent.astream(
                input_data, 
                run_config,
                stream_mode="values" 
            ):
                current_messages: List[BaseMessage] = chunk.get('messages', [])
                
                if last_message_count is None:
                    last_message_count = len(current_messages)
                    continue

                if len(current_messages) > last_message_count:
                    num_new_messages = len(current_messages) - last_message_count
                    new_messages = current_messages[-num_new_messages:]
                    
                    for message in new_messages:
                        yield message
                    
                    last_message_count = len(current_messages)


super_visor = SuperVisor()

async def main():
    print("=" * 60)
    print("🤖 LangGraph Agent - 대화형 모드")
    print("=" * 60)
    print("종료하려면 'quit', 'exit', 또는 'q'를 입력하세요.\n")
    
    current_chatroom_id = 111
    current_user_id = 123
    current_team_id = 1  # ✅ 실제 데이터가 있는 팀 ID
    current_api_tokens = {
        TokenSource.NOTION: "DUMMY_NOTION_TOKEN",
        TokenSource.MATTERMOST: "DUMMY_MATTERMOST_TOKEN"
    }

    while True:
        try:
            # 사용자 입력 받기
            user_input = input("💬 질문을 입력하세요: ").strip()
            
            # 종료 조건
            if user_input.lower() in ['quit', 'exit', 'q', '종료']:
                print("\n👋 프로그램을 종료합니다.")
                break
            
            # 빈 입력 처리
            if not user_input:
                print("⚠️  질문을 입력해주세요.\n")
                continue
        
            print("\n" + "-" * 60)
            print("🔄 에이전트 실행 중...\n")

            config = AgentConfig(
                    messages=[HumanMessage(content=user_input)],
                    thread_id=current_chatroom_id,
                    user_id=current_user_id,
                    team_id=current_team_id,
                    api_tokens=current_api_tokens
                )
            
            # 스트리밍 방식으로 응답 출력
            print("🤖 답변:\n")
            async for message in super_visor.astream(config):
                # AIMessage의 content를 출력
                if hasattr(message, 'content'):
                    print(message.content)
                else:
                    print(message)

            print("\n" + "-" * 60 + "\n")
            
        except KeyboardInterrupt:
            print("\n\n👋 프로그램을 종료합니다.")
        except Exception as e:
            print(f"\n❌ 오류 발생: {e}\n")
            continue
        
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 프로그램이 강제 종료되었습니다.")