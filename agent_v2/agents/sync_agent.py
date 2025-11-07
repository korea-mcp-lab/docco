# agents/sync_agent.py
"""
Notion → 문서 분류 → 임베딩 저장(Pinecone)
LangGraph 노드로 통합 가능한 Sync Agent
"""

import os, asyncio
from dotenv import load_dotenv
from typing import Dict, Any, List
from datetime import datetime
from langchain_core.messages import AIMessage
from utils.notion_client import NotionClient
from utils.db_client import save_to_mysql
from utils.document_client import classify_document, apply_technical_writing, save_as_markdown
from utils.embeddings_pinecone import embed_and_store

load_dotenv()

def sync_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    print("🚀 [SyncAgent] 노션 데이터 동기화 시작")

    notion = NotionClient()
    all_pages = notion.fetch_all_pages()
    print(f"📄 {len(all_pages)}개 페이지 발견")

    synced_pages: List[str] = []
    failed_pages: List[str] = []

    for p in all_pages:
        page_id = p["id"]
        title = p.get("title", "(제목 없음)")
        url = p.get("url", "")
        last_edited_time = p.get("last_edited_time", "")
        print(f"🔍 [{title}] (id={page_id}) 처리 중...")

        try:
            # 1️⃣ 페이지 본문 가져오기
            content = notion.fetch_page_content(page_id)

            if not content.strip():
                print(f"⚠️ [{title}] 내용이 비어있음, 건너뜀")
                continue

            # 2️⃣ 문서 타입 분류
            result = classify_document({"text": content, "file_path": title})
            doc_type = result.get("doc_type", "미분류")
            print(f"📝 분류 결과: {doc_type}")


            # 3️⃣ Technical Writing 적용
            print(f"   ✍️  Technical Writing 적용 중...")
            technical_content = apply_technical_writing(content, doc_type, title)
            
            # 4️⃣ MD 파일 저장
            md_path = save_as_markdown(title, doc_type, technical_content)
            print(f"   📁 MD 저장: {md_path}")
            
            # 5️⃣ MySQL 저장
            page_data = {
                "page_id": page_id,
                "title": title,
                "doc_type": doc_type,
                "original_content": content,
                "url": url,
                "last_edited_time": last_edited_time
            }

            mysql_success = save_to_mysql(page_data, technical_content)
            if mysql_success:
                print(f"   💾 MySQL 저장 완료")
            
            # 6️⃣ Pinecone 임베딩 저장
            doc_for_embedding = {
                "page_id": page_id,
                "title": title,
                "doc_type": doc_type,
                "summary": technical_content,
                "source": "notion",
                "last_edited_time": last_edited_time,
                "url": url
            }
            

            # 4️⃣ Pinecone에 저장
            embed_result = embed_and_store(doc_for_embedding)

            if embed_result:
                print(f"   🔢 Pinecone 저장 완료 ({embed_result['chunks']}개 청크)")

            synced_pages.append({
                "title": title,
                "doc_type": doc_type,
                "page_id": page_id,
                "md_path": md_path
            })
            
            print(f"   ✅ 완료\n")
            
        except Exception as e:
            print(f"   ❌ 오류: {e}\n")
            failed_pages.append(title)

    print("🧾 동기화 완료 요약:")
    print(f" - 성공: {len(synced_pages)}개")
    print(f" - 실패: {len(failed_pages)}개")

    for page in synced_pages[:10]:  # 최대 10개만 표시
        response_msg += f"\n- {page['title']} ({page['doc_type']})"
    
    if len(synced_pages) > 10:
        response_msg += f"\n... 외 {len(synced_pages) - 10}개"
    
    return {
        **state,
        "messages": state["messages"] + [AIMessage(content=response_msg)],
        "synced_pages": synced_pages,
        "failed_pages": failed_pages,
        "last_synced_at": datetime.now().isoformat()
    }

