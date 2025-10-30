# streamlit_app.py
import os
import logging
import streamlit as st
import asyncio
from typing import Annotated, Literal

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.graph.message import add_messages

# .env 파일에서 환경 변수 로드
from dotenv import load_dotenv
load_dotenv()

# 기본 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- 1. LangGraph 에이전트 설정 (변경 없음) ---

@st.cache_resource
def get_model():
    model = ChatOpenAI(temperature=0, model="gpt-4.1", base_url=os.getenv("OPENAI_API_BASE"))
    return model.bind_tools(all_tools)

from tools import all_tools
tool_node = ToolNode(all_tools)
model = get_model()

class AgentState(dict):
    messages: Annotated[list, add_messages]

async def agent_node(state: AgentState):
    response = await model.ainvoke(state["messages"])
    return {"messages": [response]}

def should_continue(state: AgentState) -> Literal["tools", "__end__"]:
    if state["messages"][-1].tool_calls:
        return "tools"
    return "__end__"

@st.cache_resource
def build_graph():
    graph_builder = StateGraph(AgentState)
    graph_builder.add_node("agent", agent_node)
    graph_builder.add_node("tools", tool_node)
    graph_builder.set_entry_point("agent")
    graph_builder.add_conditional_edges("agent", should_continue)
    graph_builder.add_edge("tools", "agent")
    return graph_builder.compile()

graph = build_graph()


# --- 2. Streamlit UI 및 상태 관리 ---

st.set_page_config(page_title="🤖 ReAct AI 에이전트", layout="wide")
st.title("🤖 ReAct AI 에이전트")
st.markdown("에이전트의 사고 과정과 최종 답변을 분리된 카드로 확인합니다.")

# ✨ 세션 상태 구조 개선: assistant 메시지는 'thoughts'와 'answer'를 가짐
if "messages" not in st.session_state:
    st.session_state.messages = []

# ✨ 개선된 UI 렌더링 루프
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.markdown(message["content"])
        else: # assistant 역할일 때
            # 사고 과정은 접혀있는 expander에 표시
            with st.expander("🤔 에이전트의 ReAct 과정 보기"):
                st.markdown(message.get("thoughts", ""), unsafe_allow_html=True)
            # 최종 답변은 success 카드에 표시
            st.success(f"**✅ 최종 답변**\n\n{message.get('answer', '')}")


# --- 3. 사용자 입력 및 분리된 카드 시각화 ---

async def run_agent_and_display(inputs):
    """
    에이전트를 실행하고 ReAct 과정과 최종 답변을 분리된 카드로 UI에 표시
    """
    thought_process_md = ""
    final_answer = ""

    # UI 응답 영역을 미리 만듦
    with st.chat_message("assistant"):
        # 사고 과정을 실시간으로 보여줄 expander
        expander = st.expander("🤔 에이전트의 ReAct 과정 보기", expanded=True)
        # 최종 답변이 표시될 placeholder
        answer_placeholder = st.empty()
        answer_placeholder.info("✅ 최종 답변을 생성 중입니다...")

    # astream을 통해 에이전트의 각 단계를 실시간으로 스트리밍
    async for event in graph.astream(inputs):
        if "agent" in event:
            agent_message = event["agent"]['messages'][-1]
            if agent_message.tool_calls:
                for tool_call in agent_message.tool_calls:
                    thought_process_md += (
                        f"**생각:** `{tool_call['name']}` 도구가 필요합니다. (인자: `{tool_call['args']}`)\n\n"
                        f"**행동:** `{tool_call['name']}` 도구를 실행합니다.\n\n---\n"
                    )
                    expander.markdown(thought_process_md, unsafe_allow_html=True)
            elif agent_message.content:
                final_answer = agent_message.content

        if "tools" in event:
            tool_messages = event["tools"]['messages']
            for tool_msg in tool_messages:
                thought_process_md += (
                    f"**관찰:** `{tool_msg.name}` 실행 결과:\n"
                    f"```\n{tool_msg.content}\n```\n---\n"
                )
                expander.markdown(thought_process_md, unsafe_allow_html=True)
    
    # 최종 답변을 success 카드로 표시
    answer_placeholder.success(f"**✅ 최종 답변**\n\n{final_answer}")
    
    # ✨ 세션 기록에 분리된 형태로 저장
    st.session_state.messages.append({
        "role": "assistant",
        "thoughts": thought_process_md,
        "answer": final_answer
    })


if prompt := st.chat_input("무엇을 도와드릴까요?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 대화 기록을 LangChain 메시지 형식으로 변환
    message_history = []
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            message_history.append(HumanMessage(content=msg["content"]))
        else:
            # ✨ 맥락 유지를 위해 이전 답변만 AIMessage로 전달
            message_history.append(AIMessage(content=msg.get("answer", "")))
    
    inputs = {"messages": message_history}
    
    asyncio.run(run_agent_and_display(inputs))