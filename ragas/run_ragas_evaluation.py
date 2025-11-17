"""
RAGAS 평가 실행 스크립트
RAG 시스템을 평가하고 결과를 저장합니다.
"""

import json
from pathlib import Path
import sys
import os
from dotenv import load_dotenv

load_dotenv()

# Python 경로 설정 (BE 디렉토리를 sys.path에 추가)
BE_DIR = Path(__file__).parent.parent  # /Users/dragon/Desktop/S13P31A404/BE
if str(BE_DIR) not in sys.path:
    sys.path.insert(0, str(BE_DIR))

print(f"🔧 Python 경로 추가: {BE_DIR}")

# 패키지 버전 확인 및 설치 안내
try:
    from datasets import Dataset
    from langchain.chat_models import init_chat_model
    from langchain_openai import OpenAIEmbeddings
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        answer_relevancy,
        context_recall,
        context_precision,
        answer_correctness,
        answer_similarity
    )
except ImportError as e:
    print(f"\n❌ 필수 패키지 import 오류: {e}\n")
    print("💡 다음 명령어로 패키지를 설치/업데이트하세요:\n")
    print("pip install --upgrade ragas")
    print("pip install --upgrade langchain")
    print("pip install --upgrade langchain-core")
    print("pip install --upgrade langchain-openai")
    print("pip install --upgrade datasets")
    print("pip install --upgrade openai")
    print("\n또는 한번에:")
    print("pip install --upgrade ragas langchain langchain-core langchain-openai datasets openai\n")
    sys.exit(1)

# OpenAI API 키 및 설정 확인
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")

if not OPENAI_API_KEY:
    raise ValueError(
        "⚠️  OpenAI API 키가 설정되지 않았습니다.\n"
        "💡 .env 파일에 OPENAI_API_KEY를 추가하세요."
    )

print(f"✅ OpenAI API 키 확인 완료: {OPENAI_API_KEY[:7]}...{OPENAI_API_KEY[-4:]}")
print(f"✅ 사용 모델: {OPENAI_MODEL}")
print(f"✅ API Base URL: {OPENAI_API_BASE}\n")

# RAG 시스템 import (실제 경로에 맞게 수정)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


# 실제 RAG 시스템 함수 import
# from your_rag_module import get_rag_response, get_retriever
# 또는 직접 구현된 RAG 함수 사용

# 스크립트 디렉토리 기준 경로 설정
SCRIPT_DIR = Path(__file__).parent
DEFAULT_TEST_FILE = SCRIPT_DIR / "ragas_testset.txt"


def load_test_questions(file_path: str = None):
    """
    ragas_testset.txt 파일에서 테스트 질문 로드
    JSON Lines 형식:
    {"id": 1, "question": "...", "answer": "", "contexts": [], "ground_truth": ["..."]}
    {"id": 2, "question": "...", "answer": "", "contexts": [], "ground_truth": ["..."]}
    """
    # 파일 경로 처리
    if file_path is None:
        test_file = DEFAULT_TEST_FILE
    else:
        test_file = Path(file_path)
        # 상대 경로인 경우 스크립트 디렉토리 기준으로 변환
        if not test_file.is_absolute():
            test_file = SCRIPT_DIR / test_file
    
    print(f"📂 테스트 파일 경로: {test_file.absolute()}\n")
    
    if not test_file.exists():
        raise FileNotFoundError(
            f"테스트 파일을 찾을 수 없습니다: {test_file}\n"
            f"현재 작업 디렉토리: {Path.cwd()}\n"
            f"스크립트 디렉토리: {SCRIPT_DIR}"
        )
    
    questions = []
    ground_truths = []
    test_ids = []
    
    with open(test_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                data = json.loads(line)
                
                # 필수 필드 확인
                if 'question' not in data:
                    print(f"⚠️  경고: {line_num}번째 줄에 'question' 필드가 없습니다.")
                    continue
                
                question = data['question']
                
                # ground_truth 처리 (리스트 또는 문자열)
                if 'ground_truth' in data:
                    gt = data['ground_truth']
                    if isinstance(gt, list) and len(gt) > 0:
                        ground_truth = gt[0]  # 첫 번째 정답 사용
                    elif isinstance(gt, str):
                        ground_truth = gt
                    else:
                        ground_truth = "정답 없음"
                else:
                    ground_truth = "정답 없음"
                
                questions.append(question)
                ground_truths.append(ground_truth)
                test_ids.append(data.get('id', line_num))
                
            except json.JSONDecodeError as e:
                print(f"⚠️  경고: {line_num}번째 줄 JSON 파싱 오류: {e}")
                continue
    
    if not questions:
        raise ValueError("유효한 테스트 질문이 없습니다. 파일 형식을 확인하세요.")
    
    print(f"✅ {len(questions)}개의 테스트 질문 로드 완료\n")
    return questions, ground_truths, test_ids


def get_rag_response_with_context(question: str):
    """
    RAG 시스템에서 질문에 대한 답변과 컨텍스트 추출
    
    ⚠️  실제 RAG 시스템을 연동해야 합니다!
    아래 여러 방법 중 하나를 선택하여 주석을 해제하고 사용하세요.
    """
    try:
        # ==========================================
        # 🔥 방법 1: StateGraph 기반 RAG 사용 (추천)
        # ==========================================
        # 여러 가능한 import 경로 시도
        rag_graph = None
        import_errors = []
        
        # 시도 1: app.core.agents.rag_agent
        try:
            from BE.app.core.agents.rag_agent import rag_graph
            print(f"  ✅ RAG 모듈 로드 성공: app.core.agents.rag_agent")
        except ImportError as e:
            import_errors.append(f"app.core.agents.rag_agent: {e}")
        
        # 시도 2: app.agents.rag_agent
        if rag_graph is None:
            try:
                from BE.app.core.agents.rag_agent import rag_graph
                print(f"  ✅ RAG 모듈 로드 성공: app.agents.rag_agent")
            except ImportError as e:
                import_errors.append(f"app.agents.rag_agent: {e}")
        
        # 시도 3: core.agents.rag_agent
        if rag_graph is None:
            try:
                from BE.app.core.agents.rag_agent import rag_graph
                print(f"  ✅ RAG 모듈 로드 성공: core.agents.rag_agent")
            except ImportError as e:
                import_errors.append(f"core.agents.rag_agent: {e}")
        
        # 시도 4: 상대 import (같은 디렉토리)
        if rag_graph is None:
            try:
                # app 디렉토리 내에서 실행 중인 경우
                sys.path.insert(0, str(Path(__file__).parent))
                from BE.app.core.agents.rag_agent import rag_graph
                print(f"  ✅ RAG 모듈 로드 성공: agents.rag_agent")
            except ImportError as e:
                import_errors.append(f"agents.rag_agent: {e}")
        
        # 모든 import 실패
        if rag_graph is None:
            raise ImportError(
                "\n❌ RAG 모듈을 찾을 수 없습니다!\n\n"
                "시도한 import 경로:\n" + 
                "\n".join(f"  - {err}" for err in import_errors) +
                "\n\n💡 해결 방법:\n"
                "  1. RAG agent 파일이 다음 위치 중 하나에 있는지 확인:\n"
                f"     - {BE_DIR}/app/core/agents/rag_agent.py\n"
                f"     - {BE_DIR}/app/agents/rag_agent.py\n"
                f"     - {BE_DIR}/core/agents/rag_agent.py\n"
                "  2. 파일이 다른 위치에 있다면 아래 코드에서 import 경로를 수정하세요\n"
                "  3. rag_graph가 해당 파일에 정의되어 있는지 확인하세요\n"
            )
        
        # StateGraph 실행 (비동기 처리)
        import asyncio
        
        # 비동기 함수 정의 - RAG agent가 기대하는 모든 필드 포함
        async def run_rag_async():
            return await rag_graph.ainvoke({
                "query": question,
                "team_id": os.getenv("DEFAULT_TEAM_ID", "default_team"),  # 환경변수 또는 기본값
                "documents": [],
                "context": "",
                "answer": "",
                "metadata": {}
            })
        
        # 이벤트 루프 처리 (DeprecationWarning 해결)
        try:
            # Python 3.10+ 권장 방식
            result = asyncio.run(run_rag_async())
        except RuntimeError as e:
            # 이미 실행 중인 이벤트 루프가 있는 경우
            if "cannot be called from a running event loop" in str(e):
                try:
                    import nest_asyncio
                    nest_asyncio.apply()
                    loop = asyncio.get_event_loop()
                    result = loop.run_until_complete(run_rag_async())
                except ImportError:
                    raise RuntimeError(
                        "\n❌ 중첩된 이벤트 루프 실행 실패\n\n"
                        "💡 nest_asyncio 설치 필요:\n"
                        "   pip install nest-asyncio\n"
                    )
            else:
                raise
        
        # 결과에서 답변과 컨텍스트 추출
        answer = result.get('answer', '')
        
        # 컨텍스트 추출 (여러 형식 지원)
        contexts = []
        
        # 방법 1: context 필드에서 직접 추출
        if 'context' in result and result['context']:
            context_text = result['context']
            # context가 하나의 긴 문자열인 경우 분할
            if isinstance(context_text, str):
                # 문단 단위로 분할 (빈 줄 기준)
                contexts = [ctx.strip() for ctx in context_text.split('\n\n') if ctx.strip()]
                if not contexts:
                    # 줄바꿈 기준으로 분할
                    contexts = [ctx.strip() for ctx in context_text.split('\n') if ctx.strip()]
        
        # 방법 2: documents 필드에서 추출
        if not contexts and 'documents' in result and result['documents']:
            for doc in result['documents']:
                if hasattr(doc, 'page_content'):
                    contexts.append(doc.page_content)
                elif isinstance(doc, dict):
                    if 'page_content' in doc:
                        contexts.append(doc['page_content'])
                    elif 'content' in doc:
                        contexts.append(doc['content'])
                    elif 'text' in doc:
                        contexts.append(doc['text'])
                else:
                    contexts.append(str(doc))
        
        # 방법 3: retrieved_documents 필드에서 추출
        if not contexts and 'retrieved_documents' in result:
            for doc in result['retrieved_documents']:
                if hasattr(doc, 'page_content'):
                    contexts.append(doc.page_content)
                elif isinstance(doc, dict) and 'page_content' in doc:
                    contexts.append(doc['page_content'])
                else:
                    contexts.append(str(doc))
        
        # 컨텍스트가 없는 경우 기본값
        if not contexts:
            contexts = ["검색된 컨텍스트가 없습니다."]
        
        print(f"  ✅ 답변 생성 완료: {len(answer)} 글자, 컨텍스트 {len(contexts)}개")
        return answer, contexts

        
        # ==========================================
        # 🔥 방법 2: RAG Agent 클래스 사용
        # ==========================================
        """
        from app.agents.rag_agent import RAGAgent
        
        rag_agent = RAGAgent()
        result = rag_agent.query(question)
        
        answer = result.get('answer', '')
        
        # source_documents에서 컨텍스트 추출
        contexts = []
        if 'source_documents' in result:
            for doc in result['source_documents']:
                if hasattr(doc, 'page_content'):
                    contexts.append(doc.page_content)
                elif isinstance(doc, dict) and 'page_content' in doc:
                    contexts.append(doc['page_content'])
                else:
                    contexts.append(str(doc))
        
        if not contexts:
            contexts = ["검색된 컨텍스트가 없습니다."]
        
        print(f"  ✅ 답변 생성 완료: {len(answer)} 글자, 컨텍스트 {len(contexts)}개")
        return answer, contexts
        """
        
        # ==========================================
        # 🔥 방법 3: LangChain RetrievalQA 사용
        # ==========================================
        """
        from langchain.chains import RetrievalQA
        from langchain_community.vectorstores import Chroma
        from langchain_openai import OpenAIEmbeddings, ChatOpenAI
        
        # LLM 초기화
        llm = ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_API_BASE")
        )
        
        # 벡터스토어 로드
        embeddings = OpenAIEmbeddings(
            api_key=os.getenv("OPENAI_API_KEY")
        )
        
        vectorstore = Chroma(
            collection_name="medical_docs",
            embedding_function=embeddings,
            persist_directory="./chroma_db"
        )
        
        # RAG 체인 구성
        qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=vectorstore.as_retriever(search_kwargs={"k": 3}),
            return_source_documents=True
        )
        
        result = qa_chain({"query": question})
        answer = result['result']
        contexts = [doc.page_content for doc in result.get('source_documents', [])]
        
        if not contexts:
            contexts = ["검색된 컨텍스트가 없습니다."]
        
        print(f"  ✅ 답변 생성 완료: {len(answer)} 글자, 컨텍스트 {len(contexts)}개")
        return answer, contexts
        """
        
        # ==========================================
        # 🔥 방법 4: 커스텀 RAG 파이프라인
        # ==========================================
        """
        from langchain.chat_models import init_chat_model
        from langchain_community.vectorstores import Chroma
        from langchain_openai import OpenAIEmbeddings
        from langchain.prompts import ChatPromptTemplate
        
        # LLM 초기화
        llm = init_chat_model(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            model_provider="openai",
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_API_BASE")
        )
        
        # 벡터스토어에서 관련 문서 검색
        embeddings = OpenAIEmbeddings(
            api_key=os.getenv("OPENAI_API_KEY")
        )
        
        vectorstore = Chroma(
            collection_name="medical_docs",
            embedding_function=embeddings,
            persist_directory="./chroma_db"
        )
        
        docs = vectorstore.similarity_search(question, k=3)
        contexts = [doc.page_content for doc in docs]
        
        if not contexts:
            contexts = ["검색된 문서가 없습니다."]
        
        # 프롬프트 템플릿
        prompt = ChatPromptTemplate.from_template(
            "다음 컨텍스트를 바탕으로 질문에 답변하세요.\n\n"
            "컨텍스트:\n{context}\n\n"
            "질문: {question}\n\n"
            "답변:"
        )
        
        # 답변 생성
        context_text = "\n\n".join(contexts)
        messages = prompt.format_messages(context=context_text, question=question)
        response = llm.invoke(messages)
        answer = response.content
        
        print(f"  ✅ 답변 생성 완료: {len(answer)} 글자, 컨텍스트 {len(contexts)}개")
        return answer, contexts
        """
        
    except ImportError as e:
        raise RuntimeError(str(e))
    except Exception as e:
        print(f"  ❌ RAG 시스템 오류 발생: {e}")
        import traceback
        traceback.print_exc()
        
        # 에러 분석 및 상세 힌트 제공
        error_message = str(e)
        install_hint = ""
        input_hint = ""
        
        if "nest_asyncio" in error_message:
            install_hint = "\n💡 nest_asyncio 설치 필요:\n   pip install nest-asyncio\n"
        
        if "KeyError" in str(type(e).__name__):
            missing_key = error_message.strip("'\"")
            input_hint = (
                f"\n💡 입력 필드 누락: '{missing_key}'\n"
                f"   - RAG agent가 '{missing_key}' 필드를 필요로 합니다\n"
                "   - rag_agent.py의 hybrid_search_node 함수를 확인하세요\n"
                "   - RAGAgentState 클래스의 필드 정의를 확인하세요\n"
                f"   - 환경변수 설정: DEFAULT_TEAM_ID (현재: {os.getenv('DEFAULT_TEAM_ID', '미설정')})\n"
            )
        
        raise RuntimeError(
            f"\n❌ RAG 시스템 실행 중 오류 발생: {e}\n"
            f"{install_hint}"
            f"{input_hint}\n"
            "💡 확인 사항:\n"
            "  1. rag_graph가 비동기(async) 함수를 사용하는 경우\n"
            "     - ainvoke()를 사용하도록 수정됨 (자동 처리)\n"
            "  2. 입력 형식이 올바른지 확인\n"
            "     - 현재 전달: {{'query': question, 'team_id': ..., 'documents': [], ...}}\n"
            "     - RAG agent의 StateGraph 정의를 확인하세요\n"
            "     - rag_agent.py의 hybrid_search_node 함수를 확인하세요\n"
            "  3. 필수 필드 확인:\n"
            "     - query: 질문 텍스트\n"
            "     - team_id: 팀 식별자 (환경변수: DEFAULT_TEAM_ID)\n"
            "     - 기타 RAGAgentState에 정의된 필드\n"
            "  4. 반환 형식이 올바른지 확인 (answer, context 포함)\n"
            "  5. OpenAI API 키가 설정되어 있는지 확인\n"
            "  6. 벡터스토어가 올바르게 초기화되었는지 확인\n\n"
            "🔍 디버깅 팁:\n"
            "  - rag_agent.py의 RAGAgentState 클래스 정의를 확인하세요\n"
            "  - hybrid_search_node 함수에서 사용하는 state 필드를 확인하세요\n"
            "  - .env 파일에 DEFAULT_TEAM_ID를 추가하세요\n"
            "  - print(result)로 반환값을 출력해보세요\n"
        )

def create_dataset_from_rag(test_file: str = None):
    """RAG 시스템 결과를 기반으로 RAGAS 평가용 데이터셋 생성"""
    print("\n" + "="*60)
    print("📚 테스트 데이터셋 생성 중...")
    print("="*60 + "\n")
    
    # 테스트 질문 로드
    questions, ground_truths, test_ids = load_test_questions(test_file)
    
    if not questions:
        raise ValueError("테스트 질문이 없습니다. ragas_testset.txt 파일을 확인하세요.")
    
    print(f"🔍 RAG 시스템으로 {len(questions)}개 질문 처리 중...\n")
    
    answers = []
    contexts_list = []
    
    # 각 질문에 대해 RAG 응답 생성
    for i, (test_id, question) in enumerate(zip(test_ids, questions), 1):
        print(f"[{i}/{len(questions)}] ID {test_id}: ", end="")
        answer, contexts = get_rag_response_with_context(question)
        
        # 답변 내용 출력 추가
        print(f"\n📝 답변 내용:")
        print(f"{'='*60}")
        print(answer)
        print(f"{'='*60}\n")
        
        answers.append(answer)
        contexts_list.append(contexts)
    
    print("\n✅ 모든 질문 처리 완료!\n")
    
    # RAGAS Dataset 형식으로 변환
    data = {
        "question": questions,
        "answer": answers,
        "contexts": contexts_list,
        "ground_truth": ground_truths
    }
    
    # 상세 데이터 저장용 (ID 포함)
    detailed_data = {
        "test_id": test_ids,
        "question": questions,
        "answer": answers,
        "contexts": contexts_list,
        "ground_truth": ground_truths
    }
    
    return Dataset.from_dict(data), data, detailed_data


def run_evaluation(test_file: str = None):
    """RAGAS 평가 실행"""
    print("\n" + "="*60)
    print("🚀 RAGAS 평가 시작")
    print("="*60 + "\n")
    
    # 결과 디렉토리 생성 (스크립트 디렉토리 기준)
    results_dir = SCRIPT_DIR / "ragas_results"
    results_dir.mkdir(exist_ok=True)
    
    # RAG 시스템 평가 데이터셋 생성
    try:
        dataset, dataset_dict, detailed_data = create_dataset_from_rag(test_file)
    except NotImplementedError as e:
        print(str(e))
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 데이터셋 생성 중 오류 발생: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # 데이터셋 저장
    with open(results_dir / "ragas_dataset.json", 'w', encoding='utf-8') as f:
        json.dump(dataset_dict, f, ensure_ascii=False, indent=2)
    
    # 상세 데이터 저장 (ID 포함)
    with open(results_dir / "ragas_dataset_detailed.json", 'w', encoding='utf-8') as f:
        json.dump(detailed_data, f, ensure_ascii=False, indent=2)
    
    print(f"💾 데이터셋 저장 완료: {len(dataset)}개 질문\n")
    
    # LLM 및 임베딩 설정 (RAGAS 호환)
    print("⚙️  LLM 및 임베딩 모델 초기화 중...")
    
    try:
        # init_chat_model 사용 (temperature 제거 - gpt-5는 기본값만 지원)
        llm = init_chat_model(
            model=OPENAI_MODEL,
            model_provider="openai",
            api_key=OPENAI_API_KEY,
            base_url=OPENAI_API_BASE
        )
        
        # OpenAI 임베딩 설정
        embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            api_key=OPENAI_API_KEY,
            base_url=OPENAI_API_BASE
        )
        
        print(f"✅ LLM 초기화 완료 (모델: {OPENAI_MODEL})")
        print(f"   ⚠️  주의: {OPENAI_MODEL}은 temperature 설정을 지원하지 않습니다 (기본값 1 사용)")
        print(f"✅ 임베딩 모델 초기화 완료\n")
        
    except Exception as e:
        print(f"❌ LLM 초기화 실패: {e}\n")
        import traceback
        traceback.print_exc()
        raise
    
    # RAGAS 평가 실행
    print("="*60)
    print("⚙️  RAGAS 메트릭 평가 실행 중...")
    print("="*60)
    print("⏳ LLM을 사용한 평가로 시간이 걸릴 수 있습니다.\n")
    
    try:
        # RAGAS 메트릭에서 temperature 사용을 방지하기 위한 설정
        import os
        os.environ["RAGAS_DO_NOT_TRACK"] = "true"
        
        # 메트릭 리스트
        metrics_to_use = [
            faithfulness,
            answer_relevancy,
            context_recall,
            context_precision,
            answer_correctness,
            answer_similarity
        ]
        
        # 메트릭에 LLM 명시적으로 할당
        for metric in metrics_to_use:
            if hasattr(metric, 'llm'):
                metric.llm = llm
        
        result = evaluate(
            dataset,
            metrics=metrics_to_use,
            llm=llm,
            embeddings=embeddings
        )
        
        print("\n✅ 평가 완료!\n")
        print(f"📊 결과 타입: {type(result)}")
        print(f"📊 결과 내용: {result}\n")
        
    except Exception as e:
        print(f"\n❌ 평가 중 오류 발생: {e}")
        print("\n💡 문제 해결:")
        print("  1. OpenAI API 키 확인")
        print("  2. API Base URL 확인")
        print("  3. 모델명 확인 (OPENAI_MODEL)")
        print(f"  4. 현재 설정: {OPENAI_MODEL} @ {OPENAI_API_BASE}")
        print("  5. gpt-5 모델은 temperature 파라미터를 지원하지 않습니다.\n")
        import traceback
        traceback.print_exc()
        raise
    
    # 결과 처리 함수
    def extract_score(value):
        """
        RAGAS 결과값을 float로 변환
        - 리스트인 경우: 평균값 계산
        - 숫자인 경우: 그대로 반환
        """
        if isinstance(value, list):
            # 리스트인 경우 평균 계산
            valid_scores = [float(v) for v in value if v is not None and not (isinstance(v, float) and v != v)]  # NaN 제외
            return sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
        elif isinstance(value, (int, float)):
            return float(value)
        else:
            print(f"⚠️  예상치 못한 값 타입: {type(value)} - {value}")
            return 0.0
    
    # 결과 저장
    print("📊 결과 처리 중...")
    results_dict = {}
    
    # RAGAS 결과 객체 처리
    try:
        # EvaluationResult 객체의 scores 속성 사용 (가장 확실한 방법)
        if hasattr(result, 'scores') and result.scores:
            print("  ✓ EvaluationResult.scores 속성 감지")
            
            # scores는 리스트이므로 첫 번째 요소 사용 또는 평균 계산
            if isinstance(result.scores, list) and len(result.scores) > 0:
                # 각 메트릭별로 점수 추출
                for metric_name in ['faithfulness', 'answer_relevancy', 'context_recall', 
                                    'context_precision', 'answer_correctness', 'answer_similarity']:
                    # 모든 샘플의 점수를 수집
                    metric_scores = []
                    for score_dict in result.scores:
                        if isinstance(score_dict, dict) and metric_name in score_dict:
                            score = score_dict[metric_name]
                            if score is not None:
                                metric_scores.append(float(score))
                    
                    # 평균 계산
                    if metric_scores:
                        avg_score = sum(metric_scores) / len(metric_scores)
                        results_dict[metric_name] = avg_score
                        print(f"    {metric_name}: {avg_score:.4f} (샘플 수: {len(metric_scores)})")
        
        # _scores_dict 속성 사용 (대체 방법)
        if not results_dict and hasattr(result, '_scores_dict'):
            print("  ✓ EvaluationResult._scores_dict 속성 감지")
            scores_dict = result._scores_dict
            for metric_name, scores in scores_dict.items():
                score = extract_score(scores)
                results_dict[metric_name] = score
                print(f"    {metric_name}: {score:.4f}")
        
        # _repr_dict 속성 사용 (또 다른 대체 방법)
        if not results_dict and hasattr(result, '_repr_dict'):
            print("  ✓ EvaluationResult._repr_dict 속성 감지")
            repr_dict = result._repr_dict
            for metric_name, score in repr_dict.items():
                score_val = extract_score(score)
                results_dict[metric_name] = score_val
                print(f"    {metric_name}: {score_val:.4f}")
        
        # to_pandas() 메서드 사용
        if not results_dict and hasattr(result, 'to_pandas'):
            print("  ✓ DataFrame 변환 시도")
            df = result.to_pandas()
            for metric_name in ['faithfulness', 'answer_relevancy', 'context_recall', 
                                'context_precision', 'answer_correctness', 'answer_similarity']:
                if metric_name in df.columns:
                    score = df[metric_name].mean()
                    results_dict[metric_name] = float(score)
                    print(f"    {metric_name}: {score:.4f}")
        
        # 결과가 비어있는 경우
        if not results_dict:
            print("\n⚠️  경고: 결과를 추출할 수 없습니다. 결과 구조 분석:")
            print(f"  - 타입: {type(result)}")
            print(f"  - hasattr(scores): {hasattr(result, 'scores')}")
            print(f"  - hasattr(_scores_dict): {hasattr(result, '_scores_dict')}")
            print(f"  - hasattr(_repr_dict): {hasattr(result, '_repr_dict')}")
            
            if hasattr(result, 'scores'):
                print(f"  - scores 내용: {result.scores}")
            
            raise ValueError(
                "\n❌ RAGAS 평가 결과를 추출할 수 없습니다.\n\n"
                "💡 디버깅 정보가 위에 출력되었습니다.\n"
                "   ragas_results_raw.json 파일을 확인하여\n"
                "   결과 구조를 분석하고 코드를 수정하세요.\n"
            )
    
    except ValueError:
        # 결과 추출 실패는 그대로 전파
        raise
    except Exception as e:
        print(f"\n❌ 결과 처리 중 예상치 못한 오류: {e}")
        import traceback
        traceback.print_exc()
        
        raise RuntimeError(
            f"\n❌ 결과 처리 실패: {e}\n\n"
            "💡 ragas_results_raw.json 파일을 확인하여\n"
            "   결과 구조를 분석하세요.\n"
        )
    
    # 전체 결과를 JSON 파일로 저장 (디버깅용)
    def convert_to_serializable(obj):
        """JSON 직렬화 가능한 형태로 변환"""
        if isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        elif isinstance(obj, (list, tuple)):
            return [convert_to_serializable(item) for item in obj]
        elif isinstance(obj, dict):
            return {key: convert_to_serializable(value) for key, value in obj.items()}
        elif hasattr(obj, '__dict__'):
            return {
                '__class__': obj.__class__.__name__,
                '__module__': obj.__class__.__module__,
                'attributes': convert_to_serializable(obj.__dict__)
            }
        else:
            return str(obj)
    
    try:
        with open(results_dir / "ragas_results_raw.json", 'w', encoding='utf-8') as f:
            # result 객체를 직렬화 가능한 형태로 변환
            raw_results = {}
            
            if hasattr(result, 'scores'):
                raw_results['scores'] = convert_to_serializable(result.scores)
            
            if hasattr(result, '_scores_dict'):
                raw_results['_scores_dict'] = convert_to_serializable(result._scores_dict)
            
            if hasattr(result, '_repr_dict'):
                raw_results['_repr_dict'] = convert_to_serializable(result._repr_dict)
            
            if hasattr(result, 'dataset'):
                raw_results['dataset_info'] = {
                    'type': str(type(result.dataset)),
                    'len': len(result.dataset) if hasattr(result.dataset, '__len__') else 'unknown'
                }
            
            # 메타 정보
            raw_results['meta'] = {
                'type': str(type(result)),
                'module': result.__class__.__module__,
                'class': result.__class__.__name__
            }
            
            json.dump(raw_results, f, ensure_ascii=False, indent=2)
            print(f"\n💾 Raw 결과 저장 완료: {results_dir / 'ragas_results_raw.json'}")
            
    except Exception as e:
        print(f"\n⚠️  Raw 결과 저장 실패: {e}")
        import traceback
        traceback.print_exc()
    
    with open(results_dir / "ragas_results.json", 'w', encoding='utf-8') as f:
        json.dump(results_dict, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 결과 저장 완료:")
    print(f"   - {results_dir / 'ragas_results.json'} (요약)")
    print(f"   - {results_dir / 'ragas_results_raw.json'} (상세)\n")
    
    # 결과 출력
    print("="*60)
    print("📊 평가 결과 요약")
    print("="*60)
    for metric, score in results_dict.items():
        emoji = "✅" if score >= 0.8 else "⚠️" if score >= 0.6 else "🚨"
        print(f"{emoji} {metric:20s}: {score:.4f}")
    
    avg_score = sum(results_dict.values()) / len(results_dict) if results_dict else 0.0
    print("-"*60)
    print(f"📈 평균 점수: {avg_score:.4f}")
    print("="*60 + "\n")
    
    # 시각화 생성
    print("="*60)
    print("📊 시각화 생성 중...")
    print("="*60 + "\n")
    
    try:
        create_visualizations(results_dict, results_dir)
        print("✅ 시각화 완료!\n")
    except Exception as e:
        print(f"⚠️  시각화 생성 실패: {e}")
        import traceback
        traceback.print_exc()
    
    return results_dict


def create_visualizations(results: dict, output_dir: Path):
    """결과 시각화 생성 (Plotly 사용)"""
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        import plotly.express as px
    except ImportError:
        print("⚠️  Plotly가 설치되어 있지 않습니다.")
        print("   pip install plotly로 설치 후 다시 시도하세요.")
        return
    
    # 1. 막대 그래프 (Bar Chart)
    print("  📊 막대 그래프 생성 중...")
    
    metrics = list(results.keys())
    scores = list(results.values())
    
    # 점수에 따른 색상 지정
    colors = ['#2ecc71' if s >= 0.8 else '#f39c12' if s >= 0.6 else '#e74c3c' for s in scores]
    
    fig_bar = go.Figure(data=[
        go.Bar(
            x=metrics,
            y=scores,
            marker_color=colors,
            text=[f'{s:.3f}' for s in scores],
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>점수: %{y:.4f}<extra></extra>'
        )
    ])
    
    fig_bar.update_layout(
        title={
            'text': '📊 RAGAS 평가 메트릭 종합',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 24}
        },
        xaxis_title='평가 메트릭',
        yaxis_title='점수',
        yaxis_range=[0, 1.1],
        template='plotly_white',
        height=500
    )
    
    # 기준선 추가
    fig_bar.add_hline(y=0.8, line_dash="dash", line_color="green", 
                      annotation_text="우수 (0.8)", annotation_position="right")
    fig_bar.add_hline(y=0.6, line_dash="dash", line_color="orange", 
                      annotation_text="보통 (0.6)", annotation_position="right")
    
    fig_bar.write_html(str(output_dir / "bar_chart.html"))
    
    # 2. 레이더 차트 (Radar Chart)
    print("  🕸️  레이더 차트 생성 중...")
    
    fig_radar = go.Figure()
    
    fig_radar.add_trace(go.Scatterpolar(
        r=scores,
        theta=metrics,
        fill='toself',
        name='현재 점수',
        line_color='#3498db',
        fillcolor='rgba(52, 152, 219, 0.3)'
    ))
    
    # 목표 점수 (0.8)
    fig_radar.add_trace(go.Scatterpolar(
        r=[0.8] * len(metrics),
        theta=metrics,
        fill='toself',
        name='목표 (0.8)',
        line_color='rgba(46, 204, 113, 0.5)',
        line_dash='dash',
        fillcolor='rgba(46, 204, 113, 0.1)'
    ))
    
    fig_radar.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 1]
            )
        ),
        title={
            'text': '🕸️ RAG 시스템 성능 레이더 차트',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 24}
        },
        showlegend=True,
        height=600,
        template='plotly_white'
    )
    
    fig_radar.write_html(str(output_dir / "radar_chart.html"))
    
    # 3. 비교 차트 (현재 vs 목표)
    print("  🎯 비교 차트 생성 중...")
    
    fig_comparison = go.Figure()
    
    fig_comparison.add_trace(go.Bar(
        name='현재 점수',
        x=metrics,
        y=scores,
        marker_color='#3498db',
        text=[f'{s:.3f}' for s in scores],
        textposition='outside'
    ))
    
    fig_comparison.add_trace(go.Bar(
        name='목표 (0.8)',
        x=metrics,
        y=[0.8] * len(metrics),
        marker_color='rgba(46, 204, 113, 0.5)',
        text=['0.800'] * len(metrics),
        textposition='outside'
    ))
    
    fig_comparison.update_layout(
        title={
            'text': '🎯 현재 성능 vs 목표 비교',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 24}
        },
        xaxis_title='평가 메트릭',
        yaxis_title='점수',
        yaxis_range=[0, 1.1],
        barmode='group',
        template='plotly_white',
        height=500
    )
    
    fig_comparison.write_html(str(output_dir / "comparison_chart.html"))
    
    # 4. 종합 대시보드
    print("  📈 종합 대시보드 생성 중...")
    
    fig_dashboard = make_subplots(
        rows=2, cols=2,
        subplot_titles=('📊 메트릭별 점수', '🕸️ 레이더 차트', 
                        '🎯 현재 vs 목표', '📊 평균 점수'),
        specs=[
            [{"type": "bar"}, {"type": "polar"}],
            [{"type": "bar"}, {"type": "indicator"}]
        ],
        vertical_spacing=0.15,
        horizontal_spacing=0.15
    )
    
    # 막대 그래프
    fig_dashboard.add_trace(
        go.Bar(x=metrics, y=scores, marker_color=colors, showlegend=False),
        row=1, col=1
    )
    
    # 레이더 차트
    fig_dashboard.add_trace(
        go.Scatterpolar(r=scores, theta=metrics, fill='toself', name='현재'),
        row=1, col=2
    )
    fig_dashboard.add_trace(
        go.Scatterpolar(r=[0.8]*len(metrics), theta=metrics, fill='toself', 
                        name='목표', line_dash='dash'),
        row=1, col=2
    )
    
    # 비교 차트
    fig_dashboard.add_trace(
        go.Bar(name='현재', x=metrics, y=scores, marker_color='#3498db'),
        row=2, col=1
    )
    fig_dashboard.add_trace(
        go.Bar(name='목표', x=metrics, y=[0.8]*len(metrics), 
               marker_color='rgba(46, 204, 113, 0.5)'),
        row=2, col=1
    )
    
    # 평균 점수 게이지
    avg_score = sum(scores) / len(scores)
    fig_dashboard.add_trace(
        go.Indicator(
            mode="gauge+number+delta",
            value=avg_score,
            title={'text': "평균 점수"},
            delta={'reference': 0.8},
            gauge={
                'axis': {'range': [None, 1]},
                'bar': {'color': "darkblue"},
                'steps': [
                    {'range': [0, 0.6], 'color': "lightgray"},
                    {'range': [0.6, 0.8], 'color': "lightyellow"},
                    {'range': [0.8, 1], 'color': "lightgreen"}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': 0.8
                }
            }
        ),
        row=2, col=2
    )
    
    fig_dashboard.update_layout(
        title_text="<b>🎨 RAGAS 평가 결과 종합 대시보드</b>",
        title_font_size=28,
        title_x=0.5,
        height=1000,
        showlegend=True,
        template='plotly_white'
    )
    
    fig_dashboard.write_html(str(output_dir / "dashboard.html"))
    
    # HTML 리포트 생성
    print("  📄 HTML 리포트 생성 중...")
    
    html_report = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>RAGAS 평가 리포트</title>
        <style>
            body {{
                font-family: 'Arial', sans-serif;
                max-width: 1200px;
                margin: 0 auto;
                padding: 20px;
                background-color: #f5f5f5;
            }}
            .header {{
                text-align: center;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px;
                border-radius: 10px;
                margin-bottom: 30px;
            }}
            .metrics {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }}
            .metric-card {{
                background: white;
                padding: 20px;
                border-radius: 8px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .metric-name {{
                font-size: 14px;
                color: #666;
                margin-bottom: 10px;
            }}
            .metric-score {{
                font-size: 36px;
                font-weight: bold;
                margin-bottom: 5px;
            }}
            .score-excellent {{ color: #2ecc71; }}
            .score-good {{ color: #f39c12; }}
            .score-poor {{ color: #e74c3c; }}
            .chart-container {{
                background: white;
                padding: 20px;
                border-radius: 8px;
                margin-bottom: 20px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .button {{
                display: inline-block;
                padding: 10px 20px;
                background-color: #3498db;
                color: white;
                text-decoration: none;
                border-radius: 5px;
                margin: 5px;
            }}
            .button:hover {{
                background-color: #2980b9;
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🎨 RAGAS 평가 결과 리포트</h1>
            <p>평균 점수: {avg_score:.4f}</p>
        </div>
        
        <div class="metrics">
    """
    
    for metric, score in results.items():
        score_class = 'score-excellent' if score >= 0.8 else 'score-good' if score >= 0.6 else 'score-poor'
        emoji = '✅' if score >= 0.8 else '⚠️' if score >= 0.6 else '🚨'
        
        html_report += f"""
            <div class="metric-card">
                <div class="metric-name">{emoji} {metric}</div>
                <div class="metric-score {score_class}">{score:.3f}</div>
                <div style="font-size: 12px; color: #999;">
                    목표: 0.800 ({'+' if score >= 0.8 else ''}{score - 0.8:.3f})
                </div>
            </div>
        """
    
    html_report += f"""
        </div>
        
        <div style="text-align: center; margin: 30px 0;">
            <a href="dashboard.html" class="button">📊 종합 대시보드</a>
            <a href="bar_chart.html" class="button">📊 막대 그래프</a>
            <a href="radar_chart.html" class="button">🕸️ 레이더 차트</a>
            <a href="comparison_chart.html" class="button">🎯 비교 차트</a>
        </div>
        
        <div class="chart-container">
            <h2>📊 대시보드 미리보기</h2>
            <iframe src="dashboard.html" width="100%" height="1000px" frameborder="0"></iframe>
        </div>
        
        <div class="chart-container">
            <h2>💡 개선 권장사항</h2>
            <ul>
    """
    
    for metric, score in results.items():
        if score < 0.8:
            improvement = 0.8 - score
            html_report += f"""
                <li>
                    <strong>{metric}</strong>: {score:.3f} → 0.800 
                    (개선 필요: +{improvement:.3f})
                </li>
            """
    
    html_report += """
            </ul>
        </div>
    </body>
    </html>
    """
    
    with open(output_dir / "report.html", 'w', encoding='utf-8') as f:
        f.write(html_report)
    
    print(f"\n  ✅ 시각화 파일 생성 완료:")
    print(f"     - dashboard.html (종합 대시보드)")
    print(f"     - bar_chart.html (막대 그래프)")
    print(f"     - radar_chart.html (레이더 차트)")
    print(f"     - comparison_chart.html (비교 차트)")
    print(f"     - report.html (HTML 리포트)")
    print(f"\n  🌐 브라우저에서 열기:")
    print(f"     file://{(output_dir / 'report.html').absolute()}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="RAGAS 평가 실행")
    parser.add_argument(
        "--test-file", 
        type=str, 
        default=None,
        help="테스트 질문 파일 경로 (기본값: 스크립트와 같은 디렉토리의 ragas_testset.txt)"
    )
    
    args = parser.parse_args()
    
    try:
        print(f"📍 현재 작업 디렉토리: {Path.cwd()}")
        print(f"📍 스크립트 디렉토리: {SCRIPT_DIR}\n")
        
        run_evaluation(test_file=args.test_file)
        
        print("\n" + "="*60)
        print("🎉 평가 완료!")
        print("="*60)
        print(f"\n📊 결과 확인:")
        print(f"   - 시각화: file://{(SCRIPT_DIR / 'ragas_results' / 'report.html').absolute()}")
        print(f"   - JSON: {SCRIPT_DIR / 'ragas_results' / 'ragas_results.json'}\n")
        
    except NotImplementedError as e:
        # RAG 미연동 에러는 이미 메시지가 출력됨
        sys.exit(1)
    except ValueError as e:
        print(f"\n❌ 설정 오류: {e}\n")
        sys.exit(1)
    except FileNotFoundError as e:
        print(f"\n❌ 파일 오류: {e}")
        print("\n💡 해결 방법:")
        print(f"  1. 파일이 다음 위치에 있는지 확인: {DEFAULT_TEST_FILE}")
        print("  2. 또는 절대 경로로 지정:")
        print(f"     python run_ragas_evaluation.py --test-file /full/path/to/ragas_testset.txt")
        print("  3. 파일 형식 (JSON Lines):")
        print('     {"id": 1, "question": "질문1", "ground_truth": ["정답1"]}')
        print('     {"id": 2, "question": "질문2", "ground_truth": ["정답2"]}\n')
        sys.exit(1)
    except RuntimeError as e:
        print(f"\n❌ 실행 오류: {e}\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 예상치 못한 오류: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
