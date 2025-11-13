from typing import List, Dict, Any, TypedDict, Optional, Sequence
from langgraph.prebuilt import create_react_agent
import asyncio
from typing import TypedDict, Annotated, List, Dict, Any
from langchain_core.outputs import llm_result
from langgraph.graph import StateGraph, MessagesState, END
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.tools import tool
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from app.core.config import settings
import asyncio
from langgraph.checkpoint.memory import MemorySaver
from app.models.tokens import TokenSource
from langchain_core.runnables import RunnableConfig
from app.core.agents.sync_agent import sync_notion_to_database
from app.core.agents.rag_agent import rag_agent_tool

class CountFiveResponse(BaseModel):
    hasFive: bool
    count: int

class AgentConfig(BaseModel):
    messages: List[BaseMessage]
    thread_id: int
    user_id: int
    team_id: int
    api_tokens: Dict[TokenSource, str]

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

        self.tools = [
            count_five,
            sync_notion_to_database,
            rag_agent_tool
        ]
        
        self.agent = create_react_agent(
            model=self.llm,
            tools=self.tools,
            prompt="Use the tools provided to you to answer the user's question. Answer in Korean.",
            checkpointer=self.checkpointer,
        )
        
    async def astream(self, config: AgentConfig):
        input_data = {
            "messages": config.messages,
        }

        run_config = {
            "configurable": {
                "thread_id": config.thread_id, 
                "user_id": config.user_id,
                "team_id": config.team_id,
                "api_tokens": config.api_tokens
            }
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