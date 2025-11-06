from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, func, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from sqlalchemy.exc import IntegrityError
from app.models.documents import Document
from app.models.teams import Team

DATABASE_URL = "mysql+pymysql://root:1234@localhost:3306/fastapi_db"

engine = create_engine(DATABASE_URL)
Base = declarative_base()

user_team_association = None

# ===============================
# 1. Team 더미 데이터
# ===============================
dummy_teams = [
    {
        "id": 1,
        "teamCode": "A401",
        "projectName": "DocuShare AI (개발팀)",
        "description": "AI 기반 RAG 문서 요약 및 검색 시스템 개발",
        "inviteCode": "INV-DEV-ABCD"
    },
    {
        "id": 2,
        "teamCode": "A404",
        "projectName": "DocuShare AI (마케팅팀)",
        "description": "DocuShare 서비스 마케팅 및 콘텐츠 전략",
        "inviteCode": "INV-MKT-WXYZ"
    }
]

# ===============================
# 2. Document 더미 데이터 (영문 Enum 값으로 수정됨)
# ===============================
dummy_documents = [
    # --- Team ID: 1 (20개) ---
    {
        "title": "2025년 11월 1주차 주간회의",
        "content": "이번 주 주요 안건: RAG 시스템 배포 일정 논의, 4분기 OKR 중간 점검...",
        "source_url": "https://www.notion.so/team1-weekly-meeting-251101",
        "source_type": "Notion",
        "category": "meeting_minutes",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "신규 '도큐셰어' 기능 기획 회의",
        "content": "도큐셰어 기능 MVP 스펙 정의. (회의록 작성 중)",
        "source_url": "https://www.notion.so/team1-docushare-planning-251103",
        "source_type": "Notion",
        "category": "meeting_minutes",
        "status": "editing",
        "team_id": 1
    },
    {
        "title": "백엔드 아키텍처 리뷰 미팅 (2025.11.05)",
        "content": "MSA 전환 관련 논의. API Gateway 도입 검토. (회의록 초안)",
        "source_url": "https://www.notion.so/team1-backend-review-251105",
        "source_type": "Notion",
        "category": "meeting_minutes",
        "status": "draft",
        "team_id": 1
    },
    {
        "title": "3분기 팀 회고 (KPT)",
        "content": "Keep: ... Problem: ... Try: ...",
        "source_url": "https://www.notion.so/team1-q3-retrospect-251001",
        "source_type": "Notion",
        "category": "retrospect",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "알파 테스트 1차 스프린트 회고",
        "content": "사용자 피드백 취합 및 버그 리포트 분석. 다음 스프린트 개선점 도출.",
        "source_url": "https://www.notion.so/team1-alpha-sprint1-retro-251015",
        "source_type": "Notion",
        "category": "retrospect",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "2025년 10월 월간 회고",
        "content": "10월 성과: ... 11월 계획: ... (정리 중)",
        "source_url": "https://www.notion.so/team1-monthly-retro-251031",
        "source_type": "Notion",
        "category": "retrospect",
        "status": "editing",
        "team_id": 1
    },
    {
        "title": "RAG 시스템 구축 가이드 (팀 내)",
        "content": "LangChain, ChromaDB, FastAPI를 이용한 RAG 시스템 구축 절차 및 코드베이스 설명.",
        "source_url": "https://www.notion.so/team1-rag-guide-internal-tech",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "CI/CD 파이프라인 (GitHub Actions) 설정법",
        "content": "Dev, Staging, Prod 환경별 배포 자동화 워크플로우.",
        "source_url": "https://www.notion.so/team1-cicd-github-actions-guide",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "Docker-compose 기반 로컬 개발 환경 세팅",
        "content": "PostgreSQL, Redis, Meilisearch 컨테이너 설정 가이드.",
        "source_url": "https://www.notion.so/team1-docker-local-setup",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "editing",
        "team_id": 1
    },
    {
        "title": "Nginx 리버스 프록시 설정 (팀 내부망)",
        "content": "내부 서비스 연결을 위한 Nginx 리버스 프록시 설정 방법.",
        "source_url": "https://www.notion.so/team1-nginx-reverse-proxy",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "SQLAlchemy Async 세션 관리 패턴 (초안)",
        "content": "FastAPI에서 비동기 세션을 안전하게 관리하기 위한 의존성 주입 패턴.",
        "source_url": "https://www.notion.so/team1-sqlalchemy-async-pattern-draft",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "draft",
        "team_id": 1
    },
    {
        "title": "Sentry 연동 에러 트래킹 가이드",
        "content": "FastAPI에 Sentry SDK를 연동하여 서버 에러를 실시간으로 트래킹하는 방법.",
        "source_url": "https://www.notion.so/team1-sentry-integration-guide",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "[스펙] 사용자 인증 API (JWT 기반)",
        "content": "회원가입, 로그인, 토큰 갱신 API Request/Response 명세.",
        "source_url": "https://www.notion.so/team1-auth-api-spec-v1.1",
        "source_type": "Notion",
        "category": "specification",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "[스펙] 문서 업로드 (Upload) API V1",
        "content": "Notion, Web URL, PDF, TXT 파일 업로드 API 엔드포인트 정의.",
        "source_url": "https://www.notion.so/team1-upload-api-spec-v1.0",
        "source_type": "Notion",
        "category": "specification",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "[스펙] 검색 (Search) API V2",
        "content": "키워드 검색, 벡터 검색, 필터링(카테고리, 상태) 기능 명세. (수정 중)",
        "source_url": "https://www.notion.so/team1-search-api-spec-v2-wip",
        "source_type": "Notion",
        "category": "specification",
        "status": "editing",
        "team_id": 1
    },
    {
        "title": "[기획] 도큐셰어 (DocuShare) 기능 요구사항",
        "content": "문서 공유, 권한 설정, 공유 링크 생성 기능 (MVP).",
        "source_url": "https://www.notion.so/team1-docushare-requirements-mvp",
        "source_type": "Notion",
        "category": "specification",
        "status": "completed",
        "team_id": 1
    },
    {
        "title": "DB 스키마 정의서 (ERD)",
        "content": "User, Team, Document, ChatRoom 테이블 관계 정의.",
        "source_url": "https://www.notion.so/team1-db-schema-erd-v1.3",
        "source_type": "Notion",
        "category": "specification",
        "status": "editing",
        "team_id": 1
    },
    {
        "title": "[스펙] 채팅방 API (초안)",
        "content": "채팅방 생성, 메시지 전송, 히스토리 조회 API. (WebSocket 고려 중)",
        "source_url": "https://www.notion.so/team1-chatroom-api-draft",
        "source_type": "Notion",
        "category": "specification",
        "status": "draft",
        "team_id": 1
    },
    {
        "title": "알림(Notification) 시스템 기획 (초안)",
        "content": "새 문서 등록, 수정, 공유 시 알림 기능. (TBD)",
        "source_url": "https://www.notion.so/team1-notification-spec-draft",
        "source_type": "Notion",
        "category": "specification",
        "status": "draft",
        "team_id": 1
    },
    {
        "title": "[스펙] 사용자 팀 관리 API",
        "content": "팀 생성, 팀원 초대, 팀 정보 수정 API 명세.",
        "source_url": "https://www.notion.so/team1-team-management-api-spec",
        "source_type": "Notion",
        "category": "specification",
        "status": "completed",
        "team_id": 1
    },

    # --- Team ID: 2 (10개) ---
    {
        "title": "마케팅팀 11월 1주차 아이디어 회의",
        "content": "연말 프로모션 기획, SNS 채널 광고 예산 논의.",
        "source_url": "https://www.notion.so/team2-marketing-meeting-251104",
        "source_type": "Notion",
        "category": "meeting_minutes",
        "status": "completed",
        "team_id": 2
    },
    {
        "title": "블로그 콘텐츠 발행 일정 조율",
        "content": "11월 2주차: 'RAG 활용 사례', 11월 3주차: 'LLM 보안 가이드' 발행 예정.",
        "source_url": "https://www.notion.so/team2-blog-schedule-meeting-251105",
        "source_type": "Notion",
        "category": "meeting_minutes",
        "status": "editing",
        "team_id": 2
    },
    {
        "title": "2025년 3분기 마케팅 성과 회고",
        "content": "데이터 분석: 유입 채널별 전환율(CVR) 분석, 광고 효율(ROAS) 점검.",
        "source_url": "https://www.notion.so/team2-q3-marketing-retro-251005",
        "source_type": "Notion",
        "category": "retrospect",
        "status": "completed",
        "team_id": 2
    },
    {
        "title": "신규 캠페인 'AI 닥터' 런칭 회고",
        "content": "초기 반응은 긍정적이나, 타겟 유저층 확대 방안 논의 필요.",
        "source_url": "https://www.notion.so/team2-ai-doctor-campaign-retro",
        "source_type": "Notion",
        "category": "retrospect",
        "status": "completed",
        "team_id": 2
    },
    {
        "title": "SEO (검색 엔진 최적화) 기본 가이드",
        "content": "콘텐츠 마케터를 위한 SEO 기초: 키워드 리서치, 메타 태그 작성, 백링크 관리.",
        "source_url": "https://www.notion.so/team2-seo-basic-guide-for-marketers",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "completed",
        "team_id": 2
    },
    {
        "title": "Amplitude 데이터 분석 쿼리 (초안)",
        "content": "신규 유저 유입 경로(Funnel) 분석 쿼리 모음.",
        "source_url": "https://www.notion.so/team2-amplitude-query-draft",
        "source_type": "Notion",
        "category": "tech_doc",
        "status": "draft",
        "team_id": 2
    },
    {
        "title": "2025년 연말 프로모션 기획서",
        "content": "캠페인 목표, 타겟 고객, 예산안, 일정표 포함.",
        "source_url": "https://www.notion.so/team2-year-end-promotion-spec-v1",
        "source_type": "Notion",
        "category": "specification",
        "status": "completed",
        "team_id": 2
    },
    {
        "title": "신규 제휴사(A) 협업 기획 (수정중)",
        "content": "A사와의 공동 웨비나 개최 및 공동 마케팅 방안. (A사 피드백 대기)",
        "source_url": "https://www.notion.so/team2-partner-A-coop-spec-wip",
        "source_type": "Notion",
        "category": "specification",
        "status": "editing",
        "team_id": 2
    },
    {
        "title": "GA4 이벤트 트래킹 표준 정의서",
        "content": "페이지 뷰, 클릭, 전환 등 주요 이벤트 명명 규칙 및 전송 파라미터 정의.",
        "source_url": "https://www.notion.so/team2-ga4-event-tracking-spec",
        "source_type": "Notion",
        "category": "specification",
        "status": "completed",
        "team_id": 2
    },
    {
        "title": "브랜드 가이드라인 (초안)",
        "content": "로고 사용법, 기본 컬러 팔레트, 폰트 규정. (디자인팀 검토 필요)",
        "source_url": "https://www.notion.so/team2-brand-guideline-draft",
        "source_type": "Notion",
        "category": "specification",
        "status": "draft",
        "team_id": 2
    }
]

def seed_database():
    print("데이터베이스 시딩(Seeding) 시작...")
    
    # 1. 테이블 생성 (이미 있으면 통과)
    # (주의: 실제 프로젝트에서는 Alembic 같은 마이그레이션 툴로 관리해야 합니다)
    Base.metadata.create_all(bind=engine)
    print("테이블 확인 완료.")

    # 2. 세션 생성
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    try:
        # --- 3. Team(부모) 데이터 삽입 ---
        print(f"Team 데이터 {len(dummy_teams)}개 삽입 시도...")
        
        # [id]를 명시적으로 지정하여 삽입
        for team_data in dummy_teams:
            # 이미 해당 ID의 팀이 있는지 확인
            existing_team = db.get(Team, team_data["id"])
            if not existing_team:
                team_obj = Team(**team_data)
                db.add(team_obj)
            else:
                print(f"  - Team (id={team_data['id']})는 이미 존재합니다. 건너뜁니다.")
        
        db.commit()
        print("✅ Team 데이터 삽입 완료.")

        # --- 4. Document(자식) 데이터 삽입 ---
        print(f"Document 데이터 {len(dummy_documents)}개 삽입 시도...")
        
        # Document는 id가 없으므로 auto-increment를 사용
        # (단, 중복 삽입을 막기 위해 title로 간단히 확인)
        count_new = 0
        for doc_data in dummy_documents:
            existing_doc = db.query(Document).filter(Document.title == doc_data["title"]).first()
            if not existing_doc:
                doc_obj = Document(**doc_data)
                db.add(doc_obj)
                count_new += 1
        
        db.commit()
        print(f"✅ Document 데이터 {count_new}개 신규 삽입 완료.")
        
        print("\n🎉 모든 데이터 시딩 성공!")

    except IntegrityError as e:
        db.rollback()
        print(f"\n[오류] 데이터 삽입 실패: {e}")
        print("  - [원인] 외래 키 제약 조건(team_id)이 실패했거나, unique 키(teamCode 등)가 중복되었을 수 있습니다.")
    except Exception as e:
        db.rollback()
        print(f"\n[오류] 알 수 없는 오류 발생: {e}")
    finally:
        db.close()
        print("데이터베이스 세션 종료.")


if __name__ == "__main__":
    seed_database()