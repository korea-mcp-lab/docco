import enum

class DocumentStatus(str, enum.Enum):
    """
    문서의 상태를 정의하는 Enum
    - DRAFT: 초안
    - EDITING: 수정중
    - COMPLETED: 완료
    """
    DRAFT = "초안"
    EDITING = "수정중"
    COMPLETED = "완료"

class DocumentCategory(str, enum.Enum):
    """
    문서의 카테고리를 정의하는 Enum
    - MEETING_MINUTES: 회의록
    - RETROSPECT: 회고록
    - TECH_DOC: 기술문서
    - SPECIFICATION: 스펙문서
    """
    MEETING_MINUTES = "회의록"
    RETROSPECT = "회고록"
    TECH_DOC = "기술문서"
    SPECIFICATION = "스펙문서"