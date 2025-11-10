# import operator
from typing import TypedDict, Annotated, List, Dict, Any
from langchain_core.outputs import llm_result
from langgraph.graph import StateGraph, MessagesState, END
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.tools import tool
from langchain_core.output_parsers import StrOutputParser
from langgraph.prebuilt import create_react_agent
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

# from app.core.agents.supervisor_agent import supervisor_node
# from app.core.agents.rag_agent import rag_agent_node
# from app.core.agents.sync_agent import sync_agent_node
# from app.core.agents.chitchat_agent import chitchat_agent_node
import os
from config import get_setting

settings = get_setting()

# OpenAI API 키를 환경변수로 설정 (create_agent가 환경변수를 찾음)
if settings.OPENAI_API_KEY:
    os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
    print(f"✅ OPENAI_API_KEY 설정 완료: {settings.OPENAI_API_KEY[:10]}...")
else:
    print("⚠️  OPENAI_API_KEY가 설정되지 않았습니다!")

if settings.OPENAI_API_BASE:
    os.environ["OPENAI_API_BASE"] = settings.OPENAI_API_BASE
    print(f"✅ OPENAI_API_BASE 설정 완료: {settings.OPENAI_API_BASE[:10]}...")
else:
    print("⚠️  OPENAI_API_BASE 설정되지 않았습니다!")

graph_builder = StateGraph(MessagesState)

class CountFiveResponse(BaseModel):
    hasFive: bool
    count: int

@tool
def count_five(user_question: str) -> CountFiveResponse:
    """
    Only if user asks for it, counts the number of occurrences of the digit '5' in a user's input.

    This tool analyzes a given string and determines:
    - Whether the digit '5' exists in the input (`hasFive`)
    - How many times it appears (`count`)
    """
    llm = ChatOpenAI(model=settings.OPENAI_MODEL, temperature=0)
    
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
    result = count_five_chain.invoke({"user_question": user_question})
    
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

class CodeAssistantResponse(BaseModel):
    isEditingOver : bool
    questionForUser : str
    editiedCode : str

# Agent 생성 (함수 정의 후에 생성)
agent = create_react_agent(
    model=settings.OPENAI_MODEL,
    tools=[count_five],
    prompt=
    """
    Use the tools provided to you to answer the user's question.
    Answer in Korean.
    """,
)


def stream_agent(content: str):
    """
    에이전트에 메시지를 전송하고 스트리밍 응답을 받습니다.
    
    Args:
        content: 사용자 질문
        
    Yields:
        각 청크의 마지막 메시지
    """
    for chunk in agent.stream(
        {"messages": [HumanMessage(content=content)]}, 
        stream_mode="values"
    ):
        chunk['messages'][-1].pretty_print()
        yield chunk['messages'][-1]


async def astream_agent(content: str):
    """
    에이전트에 메시지를 전송하고 비동기 스트리밍 응답을 받습니다.
    
    Args:
        content: 사용자 질문
        
    Yields:
        각 청크의 마지막 메시지
    """
    async for chunk in agent.astream(
        {"messages": [HumanMessage(content=content)]}, 
        stream_mode="values"
    ):
        chunk['messages'][-1].pretty_print()
        yield chunk['messages'][-1]


def invoke_agent(content: str) -> Dict[str, Any]:
    """
    에이전트에 메시지를 전송하고 최종 응답을 받습니다.
    
    Args:
        content: 사용자 질문
        
    Returns:
        에이전트의 최종 응답
    """
    result = agent.invoke({"messages": [HumanMessage(content=content)]})
    return result


async def ainvoke_agent(content: str) -> Dict[str, Any]:
    """
    에이전트에 메시지를 전송하고 비동기로 최종 응답을 받습니다.
    
    Args:
        content: 사용자 질문
        
    Returns:
        에이전트의 최종 응답
    """
    result = await agent.ainvoke({"messages": [HumanMessage(content=content)]})
    return result






# class AgentState(TypedDict):
#     messages: Annotated[List[BaseMessage], operator.add]
#     next_agent: str  # supervisor가 결정한 다음 에이전트
#     routing_context: dict  # 라우팅 이유, 신뢰도 등
#     sync_triggered: bool  # 동기화 트리거 여부
#     answer: str  # 최종 답변
#     query: str  # 사용자 질문
#     references: List[str]  # RAG 참조 문서
#     synced_pages: List[dict]  # 동기화된 페이지 목록
#     failed_pages: List[str]  # 동기화 실패 페이지
#     last_synced_at: str  # 마지막 동기화 시간
    
# async def route_to_agent(state: AgentState) -> str:
#     """
#     Supervisor의 결정에 따라 다음 노드로 라우팅
#     (API 환경에서는 print 대신 logging 사용을 권장합니다)
#     """
#     next_agent = state.get("next_agent", "chitchat")
#     print(f"🔀 [Router] '{next_agent}'로 라우팅")
    
#     if next_agent == "rag":
#         return "rag"
#     elif next_agent == "sync":
#         return "sync"
#     else:
#         return "chitchat"

# def create_agent_graph():
#     """멀티 에이전트 LangGraph 생성 (컴파일 전)"""
    
#     workflow = StateGraph(AgentState)
    
#     # 노드 추가
#     workflow.add_node("supervisor", supervisor_node)
#     workflow.add_node("rag", rag_agent_node)
#     workflow.add_node("sync", sync_agent_node)
#     workflow.add_node("chitchat", chitchat_agent_node)
    
#     # 엣지 구성
#     workflow.set_entry_point("supervisor")
    
#     # Supervisor → 각 에이전트로 조건부 라우팅
#     workflow.add_conditional_edges(
#         "supervisor",
#         route_to_agent,
#         {
#             "rag": "rag",
#             "sync": "sync",
#             "chitchat": "chitchat",
#         }
#     )
    
#     # 각 에이전트 → END
#     workflow.add_edge("rag", END)
#     workflow.add_edge("sync", END)
#     workflow.add_edge("chitchat", END)
    
#     # 그래프 컴파일
#     return workflow.compile()

# try:
#     print("🚀 에이전트 그래프 컴파일 중...")
#     compiled_graph = create_agent_graph()
#     print("✅ 에이전트 그래프 컴파일 완료.")
# except Exception as e:
#     compiled_graph = None
    
# async def run_agent_graph(user_input: str) -> Dict[str, Any]:
    
#     """
#     미리 컴파일된 그래프를 사용하여 에이전트 실행
    
#     Args:
#         user_input: 사용자 질문
    
#     Returns:
#         API 응답에 적합한 dict
#     """
    
#     if compiled_graph is None:
#         return {"error": "그래프가 성공적으로 컴파일되지 않았습니다."}

#     # AgentState의 필수 필드를 포함하여 초기 상태 구성
#     initial_state = {
#         "messages": [HumanMessage(content=user_input)],
#         "next_agent": "",
#         "routing_context": {},
#         "sync_triggered": False,
#         "answer": "",
#         "query": user_input,
#         "references": [],
#         "synced_pages": [],
#         "failed_pages": [],
#         "last_synced_at": ""
#     }
    
#     # 그래프 실행
#     result = await compiled_graph.ainvoke(initial_state)
    
#     # 답변 추출
#     answer = result.get("answer", "")
#     if not answer and result.get("messages"):
#         # messages에서 마지막 AI 응답 추출
#         for msg in reversed(result["messages"]):
#             if hasattr(msg, 'content') and msg.content:
#                 answer = msg.content
#                 break
    
#     # API가 반환할 최종 결과
#     return {
#         "answer": answer,
#         "agent": result.get("next_agent"),
#         "routing_context": result.get("routing_context"),
#         "references": result.get("references", []),
#         "synced_pages": result.get("synced_pages", []),
#     }


# ======================================
# 🚀 메인 실행 (터미널에서 직접 실행용)
# ======================================
if __name__ == "__main__":
    import sys
    
    # Python 경로에 BE 디렉토리 추가 (상위의 상위 디렉토리)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    be_dir = os.path.dirname(os.path.dirname(current_dir))
    if be_dir not in sys.path:
        sys.path.insert(0, be_dir)
    
    print("=" * 60)
    print("🤖 LangGraph Agent - 대화형 모드")
    print("=" * 60)
    print("종료하려면 'quit', 'exit', 또는 'q'를 입력하세요.\n")
    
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
            
            # 스트리밍 방식으로 응답 출력
            for message in stream_agent(user_input):
                pass  # pretty_print()가 이미 함수 내부에서 실행됨
            
            print("\n" + "-" * 60 + "\n")
            
        except KeyboardInterrupt:
            print("\n\n👋 프로그램을 종료합니다.")
            sys.exit(0)
        except Exception as e:
            print(f"\n❌ 오류 발생: {e}\n")
            continue