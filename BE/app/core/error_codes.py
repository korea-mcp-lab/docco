from enum import Enum

class CommonErrorCode(Enum):
    INVALID_PARAMETER = "AA01"   # 잘못된 파라미터
    RESOURCE_NOT_FOUND = "GE002" # 리소스 없음 (404)
    SERVER_ERROR = "SV001"       # 서버 내부 오류 (500)

class AuthErrorCode(Enum):
    UNAUTHENTICATED = "AC001"    # 인증되지 않음 (401)
    INVALID_TOKEN = "AB002"      # 유효하지 않은 토큰 (403)
    FORBIDDEN = "AB003"          # 권한 없음 (403)