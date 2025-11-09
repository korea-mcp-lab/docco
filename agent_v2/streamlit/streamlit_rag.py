"""
Streamlit 기반 RAG 챗봇 UI
- 단일 인덱스 모드
- 비교 모드 (OpenAI vs Upstage)
- 채팅 히스토리 관리
"""

import streamlit as st
from rag_chat import (
    search_similar_documents,
    extract_source_info,
    generate_answer_with_context,
    chat,
    compare_chat
)

# ==================== 페이지 설정 ====================
st.set_page_config(
    page_title="RAG 챗봇",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== 세션 상태 초기화 ====================
if "messages" not in st.session_state:
    st.session_state.messages = []

if "chat_mode" not in st.session_state:
    st.session_state.chat_mode = "single"  # single or compare

if "index_name" not in st.session_state:
    st.session_state.index_name = "notion-sync"

# ==================== 사이드바 ====================
with st.sidebar:
    st.title("⚙️ 설정")
    
    # 모드 선택
    st.session_state.chat_mode = st.radio(
        "🔀 모드 선택",
        options=["single", "compare"],
        format_func=lambda x: "📝 단일 인덱스" if x == "single" else "📊 인덱스 비교",
        index=0 if st.session_state.chat_mode == "single" else 1
    )
    
    # 단일 모드일 때만 인덱스 선택
    if st.session_state.chat_mode == "single":
        st.session_state.index_name = st.selectbox(
            "📚 인덱스 선택",
            options=["notion-sync", "upstage-index"],
            format_func=lambda x: f"🔵 OpenAI ({x})" if x == "notion-sync" else f"🟣 Upstage ({x})"
        )
    
    # 검색 설정
    st.divider()
    st.subheader("🔍 검색 설정")
    top_k = st.slider("검색 문서 수", min_value=1, max_value=10, value=3)
    
    # 채팅 히스토리 초기화
    st.divider()
    if st.button("🗑️ 채팅 기록 삭제", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    
    # 정보
    st.divider()
    st.caption("📌 사용 팁")
    st.caption("• 단일 모드: 하나의 인덱스에서 검색")
    st.caption("• 비교 모드: 두 인덱스 결과 비교")
    st.caption("• 검색 문서 수: 참고할 문서 개수")

# ==================== 메인 페이지 ====================
st.title("🤖 RAG 챗봇")

if st.session_state.chat_mode == "single":
    st.caption(f"현재 인덱스: **{st.session_state.index_name}**")
else:
    st.caption("비교 모드: **OpenAI vs Upstage**")

st.divider()

# ==================== 채팅 히스토리 표시 ====================
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # 출처 정보 표시 (assistant 메시지에만)
        if message["role"] == "assistant" and "sources" in message:
            with st.expander("📚 참고 문서 출처"):
                for i, source in enumerate(message["sources"], 1):
                    st.markdown(f"""
                    **[{i}] {source['file_name']}**
                    - 📁 출처: {source['source']}
                    - 📄 문서 타입: {source['doc_type']}
                    - 📅 생성일: {source['created_at']}
                    - 🎯 유사도: {source['similarity_score']}
                    {f"- 🔗 [링크]({source['file_path']})" if source.get('file_path', '').startswith('http') else ''}
                    """)

# ==================== 채팅 입력 ====================
if prompt := st.chat_input("질문을 입력하세요..."):
    # 사용자 메시지 추가
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    # 사용자 메시지 표시
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # AI 응답 생성
    with st.chat_message("assistant"):
        with st.spinner("🔍 문서 검색 중..."):
            try:
                if st.session_state.chat_mode == "single":
                    # ==================== 단일 모드 ====================
                    result = chat(
                        query=prompt,
                        index_name=st.session_state.index_name,
                        top_k=top_k
                    )
                    
                    # 답변 표시
                    st.markdown(result['answer'])
                    
                    # 출처 표시
                    with st.expander("📚 참고 문서 출처", expanded=True):
                        for i, source in enumerate(result['sources'], 1):
                            st.markdown(f"""
                            **[{i}] {source['file_name']}**
                            - 📁 출처: {source['source']}
                            - 📄 문서 타입: {source['doc_type']}
                            - 📅 생성일: {source['created_at']}
                            - 🎯 유사도: {source['similarity_score']}
                            {f"- 🔗 [링크]({source['file_path']})" if source.get('file_path', '').startswith('http') else ''}
                            """)
                    
                    # 메시지 히스토리에 추가
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": result['answer'],
                        "sources": result['sources']
                    })
                
                else:
                    # ==================== 비교 모드 ====================
                    comparison = compare_chat(query=prompt, top_k=top_k)
                    
                    # 두 컬럼으로 나누어 표시
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("### 🔵 OpenAI 인덱스")
                        st.markdown(comparison['openai_result']['answer'])
                        
                        with st.expander("📚 OpenAI 출처"):
                            for i, source in enumerate(comparison['openai_result']['sources'], 1):
                                st.markdown(f"""
                                **[{i}] {source['file_name']}**
                                - 유사도: {source['similarity_score']}
                                - 문서 타입: {source['doc_type']}
                                """)
                    
                    with col2:
                        st.markdown("### 🟣 Upstage 인덱스")
                        st.markdown(comparison['upstage_result']['answer'])
                        
                        with st.expander("📚 Upstage 출처"):
                            for i, source in enumerate(comparison['upstage_result']['sources'], 1):
                                st.markdown(f"""
                                **[{i}] {source['file_name']}**
                                - 유사도: {source['similarity_score']}
                                - 문서 타입: {source['doc_type']}
                                """)
                    
                    # 비교 통계
                    st.divider()
                    st.markdown("### 📊 비교 통계")
                    
                    col1, col2, col3, col4 = st.columns(4)
                    
                    with col1:
                        st.metric(
                            "🔵 OpenAI 답변 길이",
                            f"{len(comparison['openai_result']['answer'])} 자"
                        )
                    
                    with col2:
                        st.metric(
                            "🔵 OpenAI 참고 문서",
                            f"{len(comparison['openai_result']['sources'])}개"
                        )
                    
                    with col3:
                        st.metric(
                            "🟣 Upstage 답변 길이",
                            f"{len(comparison['upstage_result']['answer'])} 자"
                        )
                    
                    with col4:
                        st.metric(
                            "🟣 Upstage 참고 문서",
                            f"{len(comparison['upstage_result']['sources'])}개"
                        )
                    
                    # 평균 유사도
                    if comparison['openai_result']['sources']:
                        openai_avg = sum(s['similarity_score'] for s in comparison['openai_result']['sources']) / len(comparison['openai_result']['sources'])
                        st.metric("🔵 OpenAI 평균 유사도", f"{openai_avg:.4f}")
                    
                    if comparison['upstage_result']['sources']:
                        upstage_avg = sum(s['similarity_score'] for s in comparison['upstage_result']['sources']) / len(comparison['upstage_result']['sources'])
                        st.metric("🟣 Upstage 평균 유사도", f"{upstage_avg:.4f}")
                    
                    # 메시지 히스토리에 추가 (비교 모드는 간단하게)
                    comparison_summary = f"""
                    **🔵 OpenAI 답변:**
                    {comparison['openai_result']['answer']}
                    
                    ---
                    
                    **🟣 Upstage 답변:**
                    {comparison['upstage_result']['answer']}
                    """
                    
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": comparison_summary,
                        "sources": comparison['openai_result']['sources'] + comparison['upstage_result']['sources']
                    })
            
            except Exception as e:
                st.error(f"❌ 오류 발생: {str(e)}")
                st.exception(e)

# ==================== 하단 정보 ====================
st.divider()
st.caption("💡 **Tip:** 비교 모드에서 두 임베딩 모델의 성능을 직접 비교해보세요!")