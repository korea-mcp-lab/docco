import enum

class DocumentStatus(str, enum.Enum):
    DRAFT = "draft"
    EDITING = "editing"
    COMPLETED = "completed"
    PUBLISHED = "published"

class DocumentCategory(str, enum.Enum):
    MEETING = "meeting"
    RETROSPECTIVE = "retrospective"
    TECHNICAL = "technical"
    SPEC = "spec"
    GUIDE = "guide"