from cryptography.fernet import Fernet
from app.core.config import get_setting
from typing import Optional

settings = get_setting()
fernet = Fernet(settings.TOKEN_ENCRYPT_KEY.encode())

def encrypt_value(value: Optional[str]) -> Optional[str]:
    """None 허용, 문자열 암호화"""
    if value is None:
        return None
    return fernet.encrypt(value.encode()).decode()

def decrypt_value(value: Optional[str]) -> Optional[str]:
    """None 허용, 문자열 복호화"""
    if value is None:
        return None
    return fernet.decrypt(value.encode()).decode()
