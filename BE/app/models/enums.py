import enum

import enum

class DocumentStatus(str, enum.Enum):
    DRAFT = "draft"
    EDITING = "editing"
    COMPLETED = "completed"

class DocumentCategory(str, enum.Enum):
    MEETING_MINUTES = "meeting_minutes"
    RETROSPECT = "retrospect"
    TECH_DOC = "tech_doc"
    SPECIFICATION = "specification"