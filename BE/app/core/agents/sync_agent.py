"""
Notion → 문서 분류 → 임베딩 저장(Pinecone)
LangGraph 노드로 통합 가능한 Sync Agent
"""
import asyncio
from typing import Dict, Any, List
from datetime import datetime
from langchain_core.messages import AIMessage
from app.utils.notion_client import NotionClient
from app.utils.document_client import classify_document, apply_technical_writing, save_as_markdown
from app.utils.embeddings_pinecone import embed_and_store

async def sync_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Notion 데이터를 동기화하는 에이전트 노드
    
    Args:
        state: LangGraph state (messages, 기타 컨텍스트 포함, team_id 포함)
    
    Returns:
        업데이트된 state (messages, synced_pages, failed_pages 등)
    """
    print("🚀 [SyncAgent] 노션 데이터 동기화 시작")
    
    # team_id 가져오기
    team_id = state.get("team_id")
    if not team_id:
        raise ValueError("❌ team_id가 state에 없습니다. supervisor에서 team_id를 전달해야 합니다.")
    
    print(f"🏢 [SyncAgent] Team ID: {team_id}")
    
    # 응답 메시지 초기화 (수정됨)
    response_msg = "📊 동기화 결과:\n"
    
    try:
        notion = NotionClient()
        all_pages = notion.fetch_all_pages()
        print(f"📄 {len(all_pages)}개 페이지 발견")
        
        if not all_pages:
            response_msg = "⚠️ Notion에서 페이지를 찾을 수 없습니다."
            return {
                **state,
                "messages": state["messages"] + [AIMessage(content=response_msg)],
                "synced_pages": [],
                "failed_pages": [],
                "last_synced_at": datetime.now().isoformat()
            }
        
        synced_pages: List[Dict[str, Any]] = []
        failed_pages: List[str] = []
        
        for p in all_pages:
            page_id = p["id"]
            title = p.get("title", "(제목 없음)")
            url = p.get("url", "")
            last_edited_time = p.get("last_edited_time", "")
            print(f"🔍 [{title}] (id={page_id}) 처리 중...")
            
            try:
                # 1️⃣ 페이지 본문 가져오기
                content = await notion.fetch_page_content(page_id)
                
                if not content.strip():
                    print(f"⚠️ [{title}] 내용이 비어있음, 건너뜀")
                    continue
                
                # 2️⃣ 문서 타입 분류
                result = await asyncio.to_thread(
                    classify_document, {"text": content, "file_path": title}
                )
                doc_type = result.get("doc_type", "미분류")
                print(f"📝 분류 결과: {doc_type}")
                
                # 3️⃣ Technical Writing 적용
                print(f"   ✍️  Technical Writing 적용 중...")
                technical_content = await asyncio.to_thread(
                    apply_technical_writing, content, doc_type, title
                )
                
                # 4️⃣ MD 파일 저장
                md_path = await asyncio.to_thread(
                    save_as_markdown, title, doc_type, technical_content
                )
                print(f"   📁 MD 저장: {md_path}")
                
                # 5️⃣ MySQL 저장
                # page_data = {
                #     "page_id": page_id,
                #     "title": title,
                #     "doc_type": doc_type,
                #     "original_content": content,
                #     "url": url,
                #     "last_edited_time": last_edited_time
                # }
                
                # mysql_success = save_to_mysql(page_data, technical_content)
                # if mysql_success:
                    # print(f"   💾 MySQL 저장 완료")
                
                # 6️⃣ Pinecone 임베딩 저장
                doc_for_embedding = {
                    "page_id": page_id,
                    "title": title,
                    "category": doc_type,
                    "content": technical_content,
                    "source_type": "notion",
                    "source_updated_at": last_edited_time,
                    "source_url": url,
                }
                
                embed_result = await embed_and_store(doc_for_embedding, team_id=team_id)
                
                if embed_result:
                    print(f"   🔢 Pinecone 저장 완료 ({embed_result['chunks']}개 청크)")
                
                synced_pages.append({
                    "title": title,
                    "doc_type": doc_type,
                    "page_id": page_id,
                    "md_path": md_path,
                    "chunks": embed_result.get("chunks", 0) if embed_result else 0
                })
                
                print(f"   ✅ 완료\n")
                
            except Exception as e:
                print(f"   ❌ 오류: {e}\n")
                failed_pages.append(title)
        
        # 결과 요약 생성
        print("🧾 동기화 완료 요약:")
        print(f" - 성공: {len(synced_pages)}개")
        print(f" - 실패: {len(failed_pages)}개")
        
        response_msg = f"✅ 동기화 완료!\n\n"
        response_msg += f"📊 성공: {len(synced_pages)}개 | 실패: {len(failed_pages)}개\n\n"
        response_msg += "**처리된 문서:**\n"
        
        for page in synced_pages[:10]:  # 최대 10개만 표시
            response_msg += f"- {page['title']} ({page['doc_type']}) - {page['chunks']}개 청크\n"
        
        if len(synced_pages) > 10:
            response_msg += f"\n... 외 {len(synced_pages) - 10}개"
        
        if failed_pages:
            response_msg += f"\n\n⚠️ 실패한 문서: {', '.join(failed_pages[:5])}"
            if len(failed_pages) > 5:
                response_msg += f" 외 {len(failed_pages) - 5}개"
        
    except Exception as e:
        print(f"❌ [SyncAgent] 치명적 오류: {e}")
        response_msg = f"❌ 동기화 중 오류 발생: {str(e)}"
        synced_pages = []
        failed_pages = []
    
    return {
        **state,
        "messages": state["messages"] + [AIMessage(content=response_msg)],
        "synced_pages": synced_pages,
        "failed_pages": failed_pages,
        "last_synced_at": datetime.now().isoformat()
    }