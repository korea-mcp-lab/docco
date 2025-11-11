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
<<<<<<< HEAD
# <<<<<<< HEAD
from app.core.config import settings
import asyncio
# =======
=======
from app.core.config import settings
import asyncio
>>>>>>> d9587528962e9e4336ba884f5d046afe4bbc9070

# from app.core.agents.supervisor_agent import supervisor_node
# from app.core.agents.rag_agent import rag_agent_node
# from app.core.agents.sync_agent import sync_agent_node
# from app.core.agents.chitchat_agent import chitchat_agent_node
# import os
# from app.core.config import get_setting


# settings = get_setting()

# OpenAI API 키를 환경변수로 설정 (create_agent가 환경변수를 찾음)
# if settings.OPENAI_API_KEY:
#     os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
#     print(f"✅ OPENAI_API_KEY 설정 완료: {settings.OPENAI_API_KEY[:10]}...")
# else:
#     print("⚠️  OPENAI_API_KEY가 설정되지 않았습니다!")
<<<<<<< HEAD

# if settings.OPENAI_API_BASE:
#     os.environ["OPENAI_API_BASE"] = settings.OPENAI_API_BASE
#     print(f"✅ OPENAI_API_BASE 설정 완료: {settings.OPENAI_API_BASE[:10]}...")
# else:
#     print("⚠️  OPENAI_API_BASE 설정되지 않았습니다!")

=======

# if settings.OPENAI_API_BASE:
#     os.environ["OPENAI_API_BASE"] = settings.OPENAI_API_BASE
#     print(f"✅ OPENAI_API_BASE 설정 완료: {settings.OPENAI_API_BASE[:10]}...")
# else:
#     print("⚠️  OPENAI_API_BASE 설정되지 않았습니다!")
>>>>>>> d9587528962e9e4336ba884f5d046afe4bbc9070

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
    
class SuperVisor:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE,
            temperature=0,
            streaming=True
        )
        
        self.tools = [count_five]
        
        self.agent = create_react_agent(
            model=self.llm,
            tools=self.tools,
            prompt=
            """
            Use the tools provided to you to answer the user's question.
            Answer in Korean.
            """
        )
        
    async def astream(self, messages: List[BaseMessage]):
        """
        에이전트에 메시지를 전송하고 비동기 스트리밍 응답을 받습니다.
        
        Args:
            content: 사용자 질문
            
        Yields:
            각 청크의 마지막 메시지
        """
        async for chunk in self.agent.astream(
            {"messages": messages}, 
            stream_mode="values"
        ):
            chunk['messages'][-1].pretty_print()
            yield chunk['messages'][-1] 
    
    async def ainvoke(self, messages: List[BaseMessage]) -> Dict[str, Any]:
        """
        에이전트에 메시지를 전송하고 최종 응답을 받습니다.
        
        Args:
            content: 사용자 질문
            
        Returns:
            에이전트의 최종 응답
        """
        
        result = await self.agent.ainvoke({"messages": messages})
        return result

# AIService 인스턴스 생성
super_visor = SuperVisor()

# @tool
# def count_five(user_question: str) -> CountFiveResponse:
#     """
#     Only if user asks for it, counts the number of occurrences of the digit '5' in a user's input.

#     This tool analyzes a given string and determines:
#     - Whether the digit '5' exists in the input (`hasFive`)
#     - How many times it appears (`count`)
#     """
#     llm = ChatOpenAI(model=settings.OPENAI_MODEL, temperature=0)
    
#     count_five_prompt = ChatPromptTemplate.from_messages([
#         (
#             "system",
#             """
#             You are a helpful assistant that counts the number of occurrences of the digit '5'.
#             Analyze the given text and return ONLY a number representing how many times the digit '5' appears.
#             Return just the number, nothing else.
#             """
#         ),
#         (
#             "user",
#             "Count the digit '5' in this text: {user_question}"
#         ),
#     ])
    
#     count_five_chain = count_five_prompt | llm | StrOutputParser()
    
#     # chain 실행하여 결과 얻기
#     result = count_five_chain.invoke({"user_question": user_question})
    
#     # 결과 파싱
#     try:
#         count = int(result.strip())
#         has_five = count > 0
#     except ValueError:
#         # LLM이 숫자를 반환하지 않은 경우 직접 카운트
#         count = user_question.count('5')
#         has_five = count > 0
    
#     # CountFiveResponse 형태로 리턴
#     return {"hasFive": has_five, "count": count}


# # Agent 생성 (함수 정의 후에 생성)
# agent = create_react_agent(
#     model=settings.OPENAI_MODEL,
#     tools=[count_five],
#     prompt=
#     """
#     Use the tools provided to you to answer the user's question.
#     Answer in Korean.
#     """,
# )


# def stream_agent(content: str):
#     """
#     에이전트에 메시지를 전송하고 스트리밍 응답을 받습니다.
    
#     Args:
#         content: 사용자 질문
        
#     Yields:
#         각 청크의 마지막 메시지
#     """
#     for chunk in agent.stream(
#         {"messages": [HumanMessage(content=content)]}, 
#         stream_mode="values"
#     ):
#         chunk['messages'][-1].pretty_print()
#         yield chunk['messages'][-1]


# async def astream_agent(content: str):
#     """
#     에이전트에 메시지를 전송하고 비동기 스트리밍 응답을 받습니다.
    
#     Args:
#         content: 사용자 질문
        
#     Yields:
#         각 청크의 마지막 메시지
#     """
#     async for chunk in agent.astream(
#         {"messages": [HumanMessage(content=content)]}, 
#         stream_mode="values"
#     ):
#         chunk['messages'][-1].pretty_print()
#         yield chunk['messages'][-1]


# def invoke_agent(content: str) -> Dict[str, Any]:
#     """
#     에이전트에 메시지를 전송하고 최종 응답을 받습니다.
    
#     Args:
#         content: 사용자 질문
        
#     Returns:
#         에이전트의 최종 응답
#     """
#     result = agent.invoke({"messages": [HumanMessage(content=content)]})
#     return result


# async def ainvoke_agent(content: str) -> Dict[str, Any]:
#     """
#     에이전트에 메시지를 전송하고 비동기로 최종 응답을 받습니다.
    
#     Args:
#         content: 사용자 질문
        
#     Returns:
#         에이전트의 최종 응답
#     """
#     result = await agent.ainvoke({"messages": [HumanMessage(content=content)]})
#     return result


# ======================================
# 🚀 메인 실행 (터미널에서 직접 실행용)
# ======================================
async def main():
    # import sys
    
    # Python 경로에 BE 디렉토리 추가 (상위의 상위 디렉토리)
    # current_dir = os.path.dirname(os.path.abspath(__file__))
    # print(f"Current Directory: {current_dir}")
    # be_dir = os.path.dirname(os.path.dirname(current_dir))
    # print(f"BE Directory: {be_dir}")
    # if be_dir not in sys.path:
        # sys.path.insert(0, be_dir)
    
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
            async for message in super_visor.astream([HumanMessage(content=user_input)]):
                pass  # pretty_print()가 이미 함수 내부에서 실행됨
            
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