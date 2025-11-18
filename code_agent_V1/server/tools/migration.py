"""레거시 코드 마이그레이션 전용 도구."""

from __future__ import annotations

from pathlib import Path
from typing import List

from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
import os

from server.config import Settings, get_settings


def create_migration_tools(workspace_root: Path, settings: Settings | None = None) -> List[BaseTool]:
    """레거시 코드 마이그레이션 전용 LangChain Tools 생성."""

    root = workspace_root.resolve()
    
    # Settings가 제공되지 않으면 가져오기
    if settings is None:
        settings = get_settings()

    def _normalise_path(relative_path: str) -> Path:
        target = (root / relative_path).resolve()
        if not str(target).startswith(str(root.resolve())):
            raise PermissionError("워크스페이스 외부 경로에 접근할 수 없습니다.")
        return target

    def _format_error(prefix: str, exc: Exception) -> str:
        return f"⚠️ {prefix}: {exc}"

    # LLM 모델 초기화 (마이그레이션용)
    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.1,  # 마이그레이션은 정확도가 중요하므로 낮은 temperature
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
    )

    @tool("migrate_java_to_javascript")
    def migrate_java_to_javascript(
        source_file: str, target_file: str, preserve_structure: bool = True
    ) -> str:
        """Java 코드를 JavaScript로 변환합니다.
        
        Args:
            source_file: 변환할 Java 파일의 상대 경로
            target_file: 생성할 JavaScript 파일의 상대 경로
            preserve_structure: 디렉토리 구조를 유지할지 여부 (기본값: True)
        
        Returns:
            변환 결과 메시지
        """
        try:
            source_path = _normalise_path(source_file)
            if not source_path.exists():
                return f"⚠️ 소스 파일을 찾을 수 없습니다: {source_file}"

            java_code = source_path.read_text(encoding="utf-8")

            # 변환 프롬프트
            migration_prompt = f"""다음 Java 코드를 JavaScript로 변환하세요.

**변환 가이드라인:**
1. **타입 시스템**: Java의 정적 타입을 JavaScript의 동적 타입으로 변환 (JSDoc 주석으로 타입 힌트 추가)
2. **클래스**: ES6 클래스 문법 사용
3. **접근 제어자**: public은 제거, private은 # 또는 클로저로 구현
4. **메서드**: function 키워드 또는 화살표 함수 사용
5. **컬렉션**: ArrayList → Array, HashMap → Object 또는 Map
6. **예외 처리**: try-catch는 유사하지만 checked exception은 제거
7. **import/export**: ES6 모듈 시스템 사용
8. **네이밍**: camelCase 유지
9. **주석**: JavaDoc을 JSDoc으로 변환
10. **의존성**: Java 표준 라이브러리는 JavaScript/Node.js 대응 라이브러리로 매핑

**원본 Java 코드:**
```java
{java_code}
```

**요구사항:**
- 기능적으로 동일한 JavaScript 코드 생성
- 최신 JavaScript 문법 사용 (ES6+)
- 주석과 문서화 유지
- 에러 처리 포함
- 변환된 코드만 반환 (설명 없이)
"""

            response = model.invoke(
                [
                    SystemMessage(
                        content="당신은 Java를 JavaScript로 변환하는 전문가입니다. 정확하고 현대적인 JavaScript 코드를 생성하세요."
                    ),
                    HumanMessage(content=migration_prompt),
                ]
            )

            js_code = response.content if hasattr(response, "content") else str(response)

            # 대상 파일 경로 생성
            if preserve_structure:
                target_path = _normalise_path(target_file)
            else:
                target_path = root / target_file

            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(js_code, encoding="utf-8")

            return f"✅ Java → JavaScript 변환 완료: {source_file} → {target_file}"

        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"Java→JavaScript 변환 중 오류({source_file})", exc)

    @tool("migrate_java_to_typescript")
    def migrate_java_to_typescript(
        source_file: str, target_file: str, preserve_structure: bool = True
    ) -> str:
        """Java 코드를 TypeScript로 변환합니다.
        
        Args:
            source_file: 변환할 Java 파일의 상대 경로
            target_file: 생성할 TypeScript 파일의 상대 경로
            preserve_structure: 디렉토리 구조를 유지할지 여부 (기본값: True)
        
        Returns:
            변환 결과 메시지
        """
        try:
            source_path = _normalise_path(source_file)
            if not source_path.exists():
                return f"⚠️ 소스 파일을 찾을 수 없습니다: {source_file}"

            java_code = source_path.read_text(encoding="utf-8")

            # 변환 프롬프트
            migration_prompt = f"""다음 Java 코드를 TypeScript로 변환하세요.

**변환 가이드라인:**
1. **타입 시스템**: Java 타입을 TypeScript 타입으로 정확히 매핑
   - String → string
   - Integer, int → number
   - Boolean, boolean → boolean
   - void → void
   - 제네릭은 그대로 유지
2. **클래스**: TypeScript 클래스 문법 사용 (접근 제어자 포함)
3. **인터페이스**: Java interface → TypeScript interface
4. **접근 제어자**: public, private, protected를 TypeScript 접근 제어자로 변환
5. **메서드**: 타입 시그니처 포함하여 변환
6. **컬렉션**: ArrayList<T> → Array<T>, HashMap<K,V> → Map<K,V>
7. **예외 처리**: try-catch 유지, 타입 지정
8. **import/export**: ES6 모듈 시스템 사용
9. **네이밍**: camelCase 유지
10. **주석**: JavaDoc을 TSDoc으로 변환
11. **타입 정의**: 모든 변수, 매개변수, 반환값에 타입 명시

**원본 Java 코드:**
```java
{java_code}
```

**요구사항:**
- 기능적으로 동일한 TypeScript 코드 생성
- 엄격한 타입 체크 통과
- 주석과 문서화 유지
- 에러 처리 포함
- 변환된 코드만 반환 (설명 없이)
"""

            response = model.invoke(
                [
                    SystemMessage(
                        content="당신은 Java를 TypeScript로 변환하는 전문가입니다. 타입 안전성을 보장하는 정확한 TypeScript 코드를 생성하세요."
                    ),
                    HumanMessage(content=migration_prompt),
                ]
            )

            ts_code = response.content if hasattr(response, "content") else str(response)

            # 대상 파일 경로 생성
            if preserve_structure:
                target_path = _normalise_path(target_file)
            else:
                target_path = root / target_file

            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(ts_code, encoding="utf-8")

            return f"✅ Java → TypeScript 변환 완료: {source_file} → {target_file}"

        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"Java→TypeScript 변환 중 오류({source_file})", exc)

    @tool("migrate_java_to_python")
    def migrate_java_to_python(
        source_file: str, target_file: str, preserve_structure: bool = True
    ) -> str:
        """Java 코드를 Python으로 변환합니다.
        
        Args:
            source_file: 변환할 Java 파일의 상대 경로
            target_file: 생성할 Python 파일의 상대 경로
            preserve_structure: 디렉토리 구조를 유지할지 여부 (기본값: True)
        
        Returns:
            변환 결과 메시지
        """
        try:
            source_path = _normalise_path(source_file)
            if not source_path.exists():
                return f"⚠️ 소스 파일을 찾을 수 없습니다: {source_file}"

            java_code = source_path.read_text(encoding="utf-8")

            # 변환 프롬프트
            migration_prompt = f"""다음 Java 코드를 Python으로 변환하세요.

**변환 가이드라인:**
1. **타입 시스템**: Java의 정적 타입을 Python의 동적 타입으로 변환 (타입 힌트는 선택적)
2. **클래스**: Python 클래스 문법 사용 (__init__, self 등)
3. **접근 제어자**: public은 제거, private은 _ 또는 __ prefix 사용
4. **메서드**: def 키워드 사용, self 매개변수 추가
5. **컬렉션**: ArrayList → list, HashMap → dict
6. **예외 처리**: try-except 사용, Exception 타입 지정
7. **import**: Python import 문법 사용
8. **네이밍**: snake_case로 변환 (PEP 8 준수)
9. **주석**: JavaDoc을 Python docstring으로 변환 (""" """ 형식)
10. **의존성**: Java 표준 라이브러리는 Python 표준 라이브러리로 매핑
11. **문자열**: String → str
12. **None 처리**: null → None

**원본 Java 코드:**
```java
{java_code}
```

**요구사항:**
- 기능적으로 동일한 Python 코드 생성
- PEP 8 스타일 가이드 준수
- 주석과 문서화 유지
- 에러 처리 포함
- 변환된 코드만 반환 (설명 없이)
"""

            response = model.invoke(
                [
                    SystemMessage(
                        content="당신은 Java를 Python으로 변환하는 전문가입니다. Pythonic하고 PEP 8을 준수하는 코드를 생성하세요."
                    ),
                    HumanMessage(content=migration_prompt),
                ]
            )

            python_code = response.content if hasattr(response, "content") else str(response)

            # 대상 파일 경로 생성
            if preserve_structure:
                target_path = _normalise_path(target_file)
            else:
                target_path = root / target_file

            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(python_code, encoding="utf-8")

            return f"✅ Java → Python 변환 완료: {source_file} → {target_file}"

        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"Java→Python 변환 중 오류({source_file})", exc)

    @tool("migrate_jquery_to_vanilla_js")
    def migrate_jquery_to_vanilla_js(
        source_file: str, target_file: str, preserve_structure: bool = True
    ) -> str:
        """jQuery 코드를 Vanilla JavaScript로 변환합니다.
        
        Args:
            source_file: 변환할 jQuery 파일의 상대 경로
            target_file: 생성할 Vanilla JavaScript 파일의 상대 경로
            preserve_structure: 디렉토리 구조를 유지할지 여부 (기본값: True)
        
        Returns:
            변환 결과 메시지
        """
        try:
            source_path = _normalise_path(source_file)
            if not source_path.exists():
                return f"⚠️ 소스 파일을 찾을 수 없습니다: {source_file}"

            jquery_code = source_path.read_text(encoding="utf-8")

            # 변환 프롬프트
            migration_prompt = f"""다음 jQuery 코드를 Vanilla JavaScript로 변환하세요.

**변환 가이드라인:**
1. **DOM 선택**: 
   - $(selector) → document.querySelector(selector) 또는 document.querySelectorAll(selector)
   - $('.class') → document.querySelectorAll('.class')
2. **이벤트 핸들러**:
   - .on('event', handler) → .addEventListener('event', handler)
   - .click(handler) → .addEventListener('click', handler)
   - **이벤트 위임 사용**: 가능한 경우 부모 요소에 이벤트 리스너를 추가하고 event.target을 사용
3. **DOM 조작**:
   - .html() → .innerHTML
   - .text() → .textContent
   - .append() → .appendChild()
   - .remove() → .remove()
   - **DOM 조작 최소화**: 여러 DOM 조작을 DocumentFragment나 한 번의 innerHTML 할당으로 배치
4. **AJAX**:
   - $.ajax() → fetch() API
   - $.get() → fetch().then()
   - $.post() → fetch() with method: 'POST'
   - async/await 패턴 사용 권장
5. **애니메이션**:
   - .fadeIn()/.fadeOut() → CSS transitions 또는 Web Animations API
   - .slideUp()/.slideDown() → CSS transitions
6. **유틸리티**:
   - $.each() → Array.forEach() 또는 for...of
   - $.map() → Array.map()
   - $.grep() → Array.filter()
7. **체이닝**: jQuery 체이닝을 변수 할당으로 변환
8. **의존성**: jQuery 의존성 제거
9. **최신 문법**: ES6+ 문법 사용 (화살표 함수, const/let, 템플릿 리터럴 등)

**함수형 프로그래밍 패턴 적용:**
- **순수 함수 사용**: 부수 효과를 최소화하고, 입력에 대해 항상 동일한 출력을 반환하는 함수 작성
- **고차 함수 활용**: map, filter, reduce 등 배열 메서드를 적극 활용
- **불변성 유지**: 원본 데이터를 변경하지 않고 새로운 데이터를 생성
- **함수 합성**: 작은 함수들을 조합하여 복잡한 로직 구현
- **함수 추출**: 반복되는 로직을 재사용 가능한 함수로 추출
- **함수가 있는 경우**: 기존 함수를 순수 함수로 변환하고, 함수형 프로그래밍 패턴을 적용

**성능 최적화:**
- **이벤트 위임**: 가능한 경우 이벤트 버블링을 활용하여 부모 요소에 단일 이벤트 리스너 추가
- **DOM 조작 최소화**: 여러 DOM 조작을 배치 처리하거나 DocumentFragment 사용
- **메모이제이션**: 반복 계산이 필요한 경우 결과를 캐싱
- **디바운싱/스로틀링**: 이벤트 핸들러에서 필요시 적용
- **선택적 렌더링**: 불필요한 DOM 업데이트 방지

**원본 jQuery 코드:**
```javascript
{jquery_code}
```

**요구사항:**
- 기능적으로 동일한 Vanilla JavaScript 코드 생성
- jQuery 의존성 완전 제거
- 최신 JavaScript 문법 사용 (ES6+)
- 함수형 프로그래밍 패턴 적용 (함수가 있는 경우)
- 성능 최적화 적용 (이벤트 위임, DOM 조작 최소화 등)
- 주석과 문서화 유지
- 에러 처리 포함
- 변환된 코드만 반환 (설명 없이)
"""

            response = model.invoke(
                [
                    SystemMessage(
                        content="당신은 jQuery를 Vanilla JavaScript로 변환하는 전문가입니다. 최신 표준 JavaScript API를 사용하여 jQuery 의존성을 완전히 제거하고, 함수형 프로그래밍 패턴과 성능 최적화 기법을 적용하세요."
                    ),
                    HumanMessage(content=migration_prompt),
                ]
            )

            vanilla_code = response.content if hasattr(response, "content") else str(response)

            # 대상 파일 경로 생성
            if preserve_structure:
                target_path = _normalise_path(target_file)
            else:
                target_path = root / target_file

            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(vanilla_code, encoding="utf-8")

            return f"✅ jQuery → Vanilla JavaScript 변환 완료: {source_file} → {target_file}"

        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"jQuery→Vanilla JS 변환 중 오류({source_file})", exc)

    return [
        migrate_java_to_javascript,
        migrate_java_to_typescript,
        migrate_java_to_python,
        migrate_jquery_to_vanilla_js,
    ]

