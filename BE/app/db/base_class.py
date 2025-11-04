from typing import Any
from sqlalchemy.ext.declarative import as_declarative, declared_attr
from sqlalchemy.ext.asyncio import AsyncAttrs

# Mysql table과 매핑되는 Python 클래스의 슈퍼 클래스 역할
@as_declarative()
class Base(AsyncAttrs):
    id: Any
    __name__: str

    @declared_attr
    def __tablename__(cls) -> str:
        return cls.__name__.lower()