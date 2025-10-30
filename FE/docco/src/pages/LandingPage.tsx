import { Link } from "react-router-dom";
import Header from "../components/common/Header";

function LandingPage() {
  return (
    <div className="min-h-screen bg-gray-50">
      <Header />
      <main className="container mx-auto px-8 py-12">
        <div className="flex items-center justify-between gap-12">
          {/* 왼쪽: 이미지 영역 */}
          <div className="flex-1">
            <div className="bg-gray-300 w-full aspect-square rounded-lg"></div>
          </div>

          {/* 오른쪽: 텍스트 및 버튼 영역 */}
          <div className="flex-1 space-y-8 self-end mb-16">
            <h1 className="text-3xl font-bold text-gray-800">
              DocCo를 체험해 보세요
            </h1>
            
            <p className="text-md text-gray-600 leading-relaxed">
              MCP & RAG 기술 기반의 프로젝트 문서 정리 및 코드 생성 Agent MCP & RAG 기술 
              기반의 프로젝트 문서 정리 및 코드 생성 AgentMCP & RAG 기술 기반의 프로젝트 문
              서 정리 및 코드 생성 Agent
            </p>

            <Link 
              to="/login" 
              className="inline-block bg-primary text-white text-md px-6 py-2 rounded hover:bg-blue-600 transition-colors"
            >
              바로 시작하기
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}

export default LandingPage;