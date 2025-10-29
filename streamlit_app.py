# streamlit_app.py
import os
import logging
import streamlit as st
import asyncio # ✨ asyncio 라이브러리를 임포트합니다.
from typing import Annotated, Literal

from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, END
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


# --- 2. Streamlit UI 및 상태 관리 (변경 없음) ---

st.set_page_config(page_title="🧠 맥락을 기억하는 AI 에이전트", layout="wide")
st.title("🧠 맥락을 기억하는 AI 에이전트")
st.markdown("Notion, Jira, GitHub와 연동하여 대화의 흐름을 기억하며 작업을 수행합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


# --- 3. 사용자 입력 및 에이전트 실행 (✨ 핵심 수정 부분) ---

# ✨ 1. 비동기 로직을 처리할 별도의 async def 함수를 정의합니다.
async def run_agent_and_display(inputs):
    final_answer = ""
    # st.chat_message 컨텍스트 안에서 UI 업데이트를 수행합니다.
    with st.chat_message("assistant"):
        status = st.status("에이전트가 생각 중입니다...")
        
        # 이제 'async for'는 'async def' 함수 안에서 안전하게 사용됩니다.
        async for event in graph.astream(inputs):
            if "agent" in event:
                agent_message = event["agent"]['messages'][-1]
                if agent_message.tool_calls:
                    for tool_call in agent_message.tool_calls:
                        status.update(label=f"🤔 도구 사용 결정: `{tool_call['name']}`")
                elif agent_message.content:
                    final_answer = agent_message.content
            if "tools" in event:
                tool_messages = event["tools"]['messages']
                for tool_msg in tool_messages:
                    status.update(label=f"🛠️ 도구 실행 완료: `{tool_msg.name}`")
        
        status.update(label="✅ 답변 생성 완료!", state="complete")
        st.markdown(final_answer)

    # 대화 기록을 세션에 저장합니다.
    st.session_state.messages.append({"role": "assistant", "content": final_answer})

# 사용자가 메시지를 입력하면
if prompt := st.chat_input("무엇을 도와드릴까요?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # LangGraph에 전달할 전체 대화 기록을 구성합니다.
    message_history = []
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            message_history.append(HumanMessage(content=msg["content"]))
        else:
            message_history.append(AIMessage(content=msg["content"]))
    
    inputs = {"messages": message_history}

    # ✨ 2. asyncio.run()을 사용하여 정의한 비동기 함수를 실행합니다.
    asyncio.run(run_agent_and_display(inputs))