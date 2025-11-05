from sqlalchemy import Column, Integer, ForeignKey, Table
from app.db.base_class import Base

# User와 Team의 N:M 관계를 위한 중개 테이블
user_team_association = Table(
    'user_team',
    Base.metadata,
    Column('user_id', Integer, ForeignKey('user._id'), primary_key=True),       
    Column('team_id', Integer, ForeignKey('team.id'), primary_key=True)        
)

