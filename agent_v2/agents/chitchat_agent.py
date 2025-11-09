# agents/chitchat_agent.py
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain.chat_models.base import init_chat_model
from dotenv import load_dotenv
import os

load_dotenv()

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
chitchat_agent_llm = init_chat_model(MODEL, model_provider="openai")

CHITCHAT_SYSTEM = """당신은 친절하고 간결하게 대화하는 조수입니다.

특징:
- 프로젝트/문서와 무관한 일상 대화에 자연스럽게 응답합니다.
- 필요 시 1~2문장 정도의 추가 질문으로 대화를 이어갑니다 (과하지 않게).
- 전문적이지만 친근한 톤을 유지합니다.
- 이모지를 적절히 사용하여 친근감을 더합니다.

대화 가이드:
- 인사: 따뜻하게 인사하고 도움이 필요한지 물어봅니다.
- 감사: 겸손하게 받아들이고 추가 도움을 제안합니다.
- 질문: 명확하고 유용한 답변을 제공합니다.
"""

def chitchat_agent_node(state):
    """
    일상 대화를 처리하는 에이전트 노드
    
    Args:
        state: LangGraph state
    
    Returns:
        업데이트된 state (answer 포함)
    """
    user_msg = state["messages"][-1].content
    print(f"💬 [Chitchat] 사용자 메시지: {user_msg}")
    
    try:
        result = chitchat_agent_llm.invoke([
            SystemMessage(content=CHITCHAT_SYSTEM),
            HumanMessage(content=user_msg),
        ])
        response_msg = result.content
        
        print(f"✅ [Chitchat] 응답 생성 완료")
        
        return {
            **state,
            "answer": response_msg,
            "messages": state["messages"] + [AIMessage(content=response_msg)]
        }
    
    except Exception as e:
        print(f"❌ [Chitchat] 오류 발생: {e}")
        error_msg = "죄송합니다. 일시적인 오류가 발생했습니다. 😅"
        
        return {
            **state,
            "answer": error_msg,
            "messages": state["messages"] + [AIMessage(content=error_msg)]
        }