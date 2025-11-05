from pydantic import BaseModel
from datetime import datetime

class ChatRoomBase(BaseModel):
    title: str | None = "New Chat"

class ChatRoomCreate(BaseModel):
    user_id: int
    team_id: int
    title: str | None = "New Chat"

class ChatRoomRead(ChatRoomBase):
    id: int
    user_id: int
    team_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class MessageCreate(BaseModel):
    user_id: int
    content: str

class MessageRead(BaseModel):
    id: int
    chat_room_id: int
    user_id: int | None
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

class DeleteSuccessData(BaseModel):
    message: str = "Chat room deleted successfully"