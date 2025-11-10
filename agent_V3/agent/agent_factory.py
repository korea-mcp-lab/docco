"""
Agent Factory - 동적으로 에이전트를 생성하고 필요한 도구를 선택하는 팩토리
"""
import os
import asyncio
from typing import Any, Dict, Optional, List

from dotenv import load_dotenv
load_dotenv(override=True)

from langgraph.checkpoint.memory import MemorySaver
from langchain_core.runnables import RunnableConfig
from langchain.chat_models.base import init_chat_model
from langchain.agents import create_agent

from agent_V3.router.prompt_router import route_prompt
from agent_V3.tool.tools import get_tools_for_context, all_tools as LOCAL_TOOLS


# ============================================================
# 🧠 1. Dynamic Agent Factory
# ============================================================
async def create_dynamic_agent(
    user_request: str
):
    """
    사용자 요청을 분석하여 동적으로 에이전트 생성
    
    Args:
        user_request: 사용자의 요청 문자열
        
    Returns:
        tuple: (agent, tool_names, routing_info)
            - agent: 생성된 LangGraph 에이전트
            - tool_names: 선택된 도구 이름 리스트
            - routing_info: 라우팅 정보 딕셔너리
    """
    print(f"\n🔍 [Agent Factory] 요청 분석: {user_request[:100]}...")
    
    # 1. 요청 분석 및 컨텍스트 추출
    contexts = analyze_request_contexts(user_request)
    print(f"📍 감지된 컨텍스트: {', '.join(contexts)}")
    
    # 2. 컨텍스트에 맞는 도구 선택
    selected_tools = []
    tool_names = []
    
    for context in contexts:
        if context in CONTEXT_TO_TOOLS:
            context_tools = CONTEXT_TO_TOOLS[context]
            for tool in context_tools:
                if tool not in selected_tools:
                    selected_tools.append(tool)
                    tool_names.append(tool.name)
    
    # 3. 도구가 없으면 기본 도구 세트 사용
    if not selected_tools:
        print("⚠️ 특정 컨텍스트를 감지하지 못함, 기본 도구 사용")
        selected_tools = [
            list_available_tools,
            get_tool_info,
            suggest_workflow
        ]
        tool_names = [tool.name for tool in selected_tools]
    
    # 4. 항상 메타 도구 추가
    meta_tools = [list_available_tools, get_tool_info, suggest_workflow]
    for tool in meta_tools:
        if tool not in selected_tools:
            selected_tools.append(tool)
            if tool.name not in tool_names:
                tool_names.append(tool.name)
    
    print(f"🛠️ 선택된 도구 ({len(selected_tools)}개): {', '.join(tool_names)}")
    
    # 5. LLM 초기화
    model = init_chat_model(
        os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        model_provider=os.getenv("MODEL_PROVIDER", "openai"),
        temperature=0
    )
    
    # 6. 도구를 LLM에 바인딩
    model_with_tools = model.bind_tools(selected_tools)
    
    # 7. 시스템 프롬프트 생성
    system_prompt = create_system_prompt(contexts, tool_names)
    
    # 8. 에이전트 상태 정의
    class AgentState(TypedDict):
        messages: Annotated[list, add_messages]
    
    # 9. 에이전트 그래프 구성
    def call_model(state: AgentState):
        messages = state["messages"]
        # 시스템 메시지 추가
        messages_with_system = [SystemMessage(content=system_prompt)] + messages
        response = model_with_tools.invoke(messages_with_system)
        return {"messages": [response]}
    
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", ToolNode(selected_tools))
    
    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges(
        "agent",
        tools_condition,
        {
            "tools": "tools",
            END: END
        }
    )
    workflow.add_edge("tools", "agent")
    
    agent = workflow.compile()
    
    # 10. 라우팅 정보 반환
    routing_info = {
        "contexts": contexts,
        "tool_count": len(selected_tools),
        "has_meta_tools": any(t.name in ["list_available_tools", "get_tool_info", "suggest_workflow"] for t in selected_tools)
    }
    
    return agent, tool_names, routing_info


# ============================================================
# 🧠 2. 실행 래퍼 (단일 질의 실행)
# ============================================================
async def run_dynamic_agent(
    user_input: str,
    checkpointer: Optional[MemorySaver] = None,
    thread_id: Optional[str] = "default"
):
    """
    주어진 사용자 입력을 기반으로 동적으로 에이전트를 생성하고 실행합니다.
    """
    agent, _, routing_info = await create_dynamic_agent(
        user_input, 
        checkpointer=checkpointer, 
        thread_id=thread_id
    )

    try:
        print(f"\n🧩 실행 요청: {user_input}")
        print(f"📍 라우팅: {routing_info}\n")

        inputs = {"messages": [{"role": "user", "content": user_input}]}
        # ✅ recursion_limit 설정 추가
        config = {
            "configurable": {"thread_id": thread_id or "default"},
            "recursion_limit": 50  # 25 → 50으로 증가
        }
        
        async for chunk in agent.astream(inputs, config=config, stream_mode="updates"):
            print(f"[CHUNK] {chunk}")

    finally:
        pass
