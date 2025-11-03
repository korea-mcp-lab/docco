# 다수의 데이터 모델을 한곳에서 연동할 수 있도록 한다.
from app.db.base_class import Base
from app.models.comments import Comment
from app.models.posts import Post