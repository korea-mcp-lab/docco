from pydantic import BaseModel
from typing import List, Dict, Any

class SummarizeRequest(BaseModel):
    """ AI Agent가 요약 요청 시 보낼 Body """
    channel_id: str
    # (추후 확장 가능: since_days: int = 1)

class ChatHistoryItem(BaseModel):
    """ 채팅 내역 스키마 """
    user_id: str
    message: str
    create_at: int

class SummarizeResponse(BaseModel):
    """ AI Agent에게 반환할 요약 대상 채팅 목록 """
    channel_id: str
    post_count: int
    chat_history: List[ChatHistoryItem]