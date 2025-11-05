import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '../components/common/Button';
import Input from '../components/common/Input';
import Card from '../components/common/Card';
import logoImg from '../assets/logo.png';
import { ssafyLogin } from '../api/auth';

export default function LandingPage() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState({
    email: '',
    password: ''
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    
    // 시뮬레이션된 로그인
    setTimeout(() => {
      setLoading(false);
      navigate('/teams');
    }, 1500);
  };

  const handleSsafyLogin = () => {
    // OAuth 로그인 페이지로 리다이렉트
    ssafyLogin();
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-indigo-50">
      <div 
        className="relative min-h-screen flex items-center justify-center"
      >
        <div className="relative z-10 max-w-7xl mx-auto px-6 grid lg:grid-cols-2 gap-12 items-center">
          {/* 왼쪽 영역 */}
          <div className="text-left">
            <div className="text-2xl font-bold text-gray-800 mb-6 leading-tight">
              MCP & RAG 기술 기반의<br />
              프로젝트 문서 정리 및 코드 생성 Agent
            </div>
            <h1 className="text-5xl lg:text-6xl font-bold text-primary mb-6 leading-tight flex items-center gap-4">
              <img src={logoImg} alt="DocCo Logo" className="w-12 h-auto lg:w-16 lg:h-auto" />
              DocCo
            </h1>
            <p className="text-xl text-gray-600 mb-8 leading-relaxed">
              프로젝트 문서를 자동으로 정리하고, AI가 코드를 생성해드립니다. 
              회의록, 회고록, 기술문서를 체계적으로 관리하고 
              자연어 질문으로 필요한 정보를 즉시 찾아보세요.
            </p>
            
            <div className="flex flex-wrap gap-4 mb-8">
              <div className="flex items-center text-gray-700 bg-white/70 px-4 py-2 rounded-lg shadow">
                <i className="ri-check-line text-green-500 mr-2 text-lg"></i>
                <span>자동 문서 분류 및 정리</span>
              </div>
              <div className="flex items-center text-gray-700 bg-white/70 px-4 py-2 rounded-lg shadow">
                <i className="ri-check-line text-green-500 mr-2 text-lg"></i>
                <span>AI 기반 코드 생성</span>
              </div>
              <div className="flex items-center text-gray-700 bg-white/70 px-4 py-2 rounded-lg shadow">
                <i className="ri-check-line text-green-500 mr-2 text-lg"></i>
                <span>실시간 질의응답</span>
              </div>
            </div>
          </div>

          {/* 오른쪽 영역 - 로그인 */}
          <div className="flex justify-center lg:justify-end">
            <Card className="w-full max-w-md">
              <div className="text-center mb-6">
                <h2 className="text-2xl font-bold text-gray-900 mb-2">
                  로그인
                </h2>
                <p className="text-gray-600">
                  계정에 로그인하여 시작하세요
                </p>
              </div>

              <form onSubmit={handleSubmit} className="space-y-4">
                <Input
                  label="이메일"
                  name="email"
                  type="email"
                  value={formData.email}
                  onChange={handleInputChange}
                  placeholder="이메일을 입력하세요"
                  icon="ri-mail-line"
                  required
                />
                
                <Input
                  label="비밀번호"
                  name="password"
                  type="password"
                  value={formData.password}
                  onChange={handleInputChange}
                  placeholder="비밀번호를 입력하세요"
                  icon="ri-lock-line"
                  required
                />

                <Button 
                  type="submit" 
                  className="w-full" 
                  size="lg"
                  loading={loading}
                >
                  로그인
                </Button>

                <div className="relative my-6">
                  <div className="absolute inset-0 flex items-center">
                    <div className="w-full border-t border-gray-300"></div>
                  </div>
                  <div className="relative flex justify-center text-sm">
                    <span className="px-2 bg-white text-gray-500">또는</span>
                  </div>
                </div>

                <Button 
                  type="button"
                  variant="outline"
                  className="w-full" 
                  size="lg"
                  onClick={handleSsafyLogin}
                >
                  <i className="ri-building-line mr-2"></i>
                  SSAFY LOGIN
                </Button>
              </form>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}
