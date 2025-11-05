from pydantic import BaseModel
from datetime import datetime

class ChatRoomBase(BaseModel):
    title: str | None = "New Chat"

class ChatRoomCreate(BaseModel):
    team_id: int
    title: str | None = "New Chat"

class ChatRoomRead(ChatRoomBase):
    id: int
    team_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class MessageCreate(BaseModel):
    content: str

class MessageRead(BaseModel):
    id: int
    chat_room_id: int
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

class DeleteSuccessData(BaseModel):
    message: str = "Chat room deleted successfully"