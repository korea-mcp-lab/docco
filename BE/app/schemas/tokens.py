from typing import Optional
from pydantic import BaseModel

class TokenSaveRequest(BaseModel):
  api_token: Optional[str] = None
  project_name: Optional[str] = None  # JIRA: URL / GitHub: Repo URL
  channel_id: Optional[str] = None
  webhook_url: Optional[str] = None