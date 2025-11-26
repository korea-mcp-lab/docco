<img src="images/logo.png"/>

<br/>

## 📚 목차

1.  [**배경**](#-배경)
2.  [**서비스 소개**](#-서비스-소개)
3.  [**핵심 기능 소개**](#-핵심-기능-소개)
4.  [**프로젝트 설계**](#-프로젝트-설계)
4.  [**성능 개선**](#️-성능-개선)
5.  [**기술 스택**](#-기술-스택)
6.  [**팀원 소개**](#-팀원-소개)

<br/>

## 배경
### 1. 반복적인 문서 작업 및 정보 분산
개발 과정에서 기능 설계 문서, 이슈 기록 문서, 회의록 문서 등 반복적인 문서 작업이 발생하며, 이 모든 것을 정리하는 데 어려움이 있습니다. 또한, 특정 자료를 찾는 데 시간이 소요됩니다.

<img src="images/problem.png"/>

<br/>

### 2. 검색 및 문서 정제의 어려움 

개발자들은 답변/해결책 검색에 하루에 대략 50분을 소요하는 것으로 나타났습니다.

<img src="images/problem2.png"/>

<br/>

## 💻 서비스 소개
**DocCo**는 `MCP(Model Context Protocol)`와 `RAG(Retrieval-Augmented Generation)` 기술을 핵심으로 하는 **AI 팀 프로젝트 어시스턴트**입니다.

프로젝트 정보가 파편화되어 있거나, 반복적인 문서 작업(기능 설계, 이슈 기록, 회의록 등)에 소요되는 시간 비용을 절감하고, 실제 개발을 지원하는 것을 목표로 합니다.

<br/>

## ✨ 핵심 기능 소개
<img src="images/service-introduction.png"/>

<br/>

### 1. 팀 단위 문서 관리 플랫폼

• 정제되지 않은 Notion 문서를 가져와 정제된 Markdown 문서로 관리할 수 있도록 지원합니다.

<img src="images/dashboard.png"/>
• 대시보드 페이지: 최근 열람한 문서 및 생성된 문서를 확인할 수 있습니다.

• 문서 종류별 분류: 문서 종류에 따른 분류로 손쉽게 문서를 확인할 수 있습니다.

<br/>

<img src="images/chatbot.png"/>

• 프로젝트 맞춤형 챗봇: 프로젝트 문서를 기반으로 질의 응답이 가능합니다.

<br/>

### 2. 다양한 플랫폼 교차 명령 수행
Agentic AI 기술을 활용하여 여러 플랫폼(Notion, Jira, Discord 등)에 걸친 복잡한 명령을 자동으로 수행합니다

<br/>

### 3. 프로젝트 맞춤형 코드 생성 (Code 어시스턴트)
<img src="images/code-generator.png"/>

문서 기반의 RAG를 진행하여 사용자 프로젝트에 맞춤화된 코드를 생성하는 Code 어시스턴트입니다.

<br/>

## 🛠️ 프로젝트 설계
DocCo의 구조는 Agentic AI와 RAG 기술의 결합에 기반합니다.

### 1. Agentic AI Flowchart
<img src="images/flowchart.png"/>

- Supervisor Agent: 사용자의 자연어 입력을 분석하고 작업을 조율하는 오케스트레이터 역할을 수행합니다.

- Tool Selection: ReAct 기반으로 현재 작업 단계에 필요한 도구(Fetch, Send, Create, Sync Tools)를 동적으로 선택하고 호출합니다.

### 2. RAG 프로세스 설계

정확도 높은 답변 생성을 위해 Hybrid Retriever와 Reranker 전략을 도입했습니다.

- Hybrid Retriever: 키워드 매칭(BM25)과 의미 기반 검색(Cosine Similarity)을 결합하여 검색의 정확도를 높였습니다.

= Reranker Strategy: 1차로 검색된 문서들에 대해 최신성(Latest)과 인기도(Popularity)를 반영하여 재순위화(Reranking)를 수행, 가장 적합한 상위 문서를 선별합니다.

<br/>

## 📈 RAG 성능 개선 및 평가
DocCo는 Ragas 프레임워크를 사용하여 RAG 시스템의 성능을 정량적으로 평가하고 개선했습니다.

### 1. Ragas 프레임워크 및 메트릭 정의
Ragas는 LLM 평가를 위한 데이터셋을 생성하고, 이를 평가하기 위한 프레임워크입니다.

<img src="images/rag-evaluation.png"/>

• 평가 영역: 주요 성능 메트릭으로는 Retrieval(정보 검색)과 Generation(답변 생성) 두 가지가 있으며, 각각 정확성, 정밀성, 관련성 등을 평가합니다.

• Faithfulness (사실 충실도): LLM의 답변이 컨텍스트(검색된 문서) 안에 실제로 존재하는 사실을 얼마나 충실하게 따르는지 평가하는 지표입니다.

• Answer Relevancy (질문-답변 관련도): LLM의 답변이 질문에 얼마나 직접적으로 대응하는지 평가하는 지표입니다.

<br/>

### 2. Code Agent - jQuery → Vanilla JS 변환 모델 성능 비교 분석
Dense 수치를 조정하는 과정을 통해 RAG 시스템의 평균 점수가 0.7027에서 0.8178로 향상되었습니다.

<img src="images/code-agent-evaluation.png"/>

<br/>

## ⚙️ 기술 스택
| 분류 | 기술 스택 |
| :---: | :--- |
| **Frontend** | ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white) ![React](https://img.shields.io/badge/React-61DAFB?style=for-the-badge&logo=react&logoColor=black) ![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white) ![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwind-css&logoColor=white) ![ESLint](https://img.shields.io/badge/ESLint-4B32C3?style=for-the-badge&logo=eslint&logoColor=white) |
| **Backend** | ![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white) ![Alembic](https://img.shields.io/badge/Alembic-6ba81e?style=for-the-badge&logo=alembic&logoColor=white)|
| **AI** | ![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white) ![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white) ![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=for-the-badge&logo=openai&logoColor=white) ![Pinecone](https://img.shields.io/badge/Pinecone-000000?style=for-the-badge&logo=pinecone&logoColor=white) <br/> ![Ragas](https://img.shields.io/badge/Ragas-FF6F61?style=for-the-badge) ![BM25](https://img.shields.io/badge/BM25-555555?style=for-the-badge) ![MCP](https://img.shields.io/badge/MCP-D97757?style=for-the-badge) |
| **Database** | ![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=for-the-badge&logo=mysql&logoColor=white) ![Redis](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white) |
| **Infra** | ![Ubuntu](https://img.shields.io/badge/Ubuntu-E95420?style=for-the-badge&logo=ubuntu&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white) |
| **Integration** | ![Notion](https://img.shields.io/badge/Notion-000000?style=for-the-badge&logo=notion&logoColor=white) ![Jira](https://img.shields.io/badge/Jira-0052CC?style=for-the-badge&logo=jira&logoColor=white) ![Discord](https://img.shields.io/badge/Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white) ![Mattermost](https://img.shields.io/badge/Mattermost-0072C6?style=for-the-badge&logo=mattermost&logoColor=white) ![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white) |
<br/>

## 👨‍👩‍👧‍👦 팀원 소개
<table>
<tr>
<td align="center" width="33%">
<img src="https://avatars.githubusercontent.com/u/88239689?v=4" width="120" height="120" style="border-radius: 50%;">
<br/>
<a href="https://github.com/Bumnote"><b>김용범</b></a>
<br/>
<i>AI</i>
</td>

<td align="center" width="33%">
<img src="https://avatars.githubusercontent.com/u/129844297?v=4" width="120" height="120" style="border-radius: 50%;">
<br/>
<a href="https://github.com/???"><b>나윤빈</b></a>
<br/>
<i>FE, AI</i>
</td>


<td align="center" width="33%">
<img src="https://avatars.githubusercontent.com/u/127483416?v=4 " width="120" height="120" style="border-radius: 50%;">
<br/>
<a href="https://github.com/IMCTZN"><b>박심인</b></a>
<br/>
<i>BE, AI</i>
</td>
</tr>

<td align="center" width="33%">
<img src="https://avatars.githubusercontent.com/u/67894738?v=4" width="120" height="120" style="border-radius: 50%;">
<br/>
<a href="https://github.com/pug9483"><b>박의균</b></a>
<br/>
<i>BE, AI</i>
</td>

<td align="center" width="33%">
<img src="https://avatars.githubusercontent.com/u/91146046?v=4" width="120" height="120" style="border-radius: 50%;">
<br/>
<a href="https://github.com/SoTaeHo"><b>소태호</b></a>
<br/>
<i>INFRA, AI</i>
</td>

<td align="center" width="33%">
<img src="https://avatars.githubusercontent.com/u/102893954?v=4" width="120" height="120" style="border-radius: 50%;">
<br/>
<a href="https://github.com/Klomachenko"><b>이규민</b></a>
<br/>
<i>AI</i>
</td>
</tr>
</table>