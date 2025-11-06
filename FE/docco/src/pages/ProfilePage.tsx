import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import { useParams } from 'react-router-dom';
import { useAuthStore } from '../store/useAuthStore';

export default function ProfilePage() {
  const { teamId } = useParams();
  const userData = useAuthStore((state) => state.user);
  
  // 사용자 정보가 없으면 로딩 표시
  if (!userData) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Header teamId={teamId} />
        <div className="flex items-center justify-center min-h-[calc(100vh-64px)]">
          <div className="text-center">
            <i className="ri-loader-4-line animate-spin text-4xl text-primary mb-4"></i>
            <p className="text-gray-600">사용자 정보를 불러오는 중...</p>
          </div>
        </div>
      </div>
    );
  }
  
  return (
    <div className="min-h-screen bg-gray-50">
      <Header 
        teamId={teamId}
      />
      
      {/* 마이페이지 헤더 */}
      <div className="max-w-6xl mx-auto p-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">마이페이지</h1>
          <p className="text-gray-600 mt-1">계정 정보와 설정을 관리하세요</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* 사이드바(왼쪽) */}
          <div className="lg:col-span-1">
            {/* 프로필 카드 */}
            <Card>
              <div className="text-center">
                <div className="w-20 h-20 bg-primary rounded-full flex items-center justify-center mx-auto mb-4">
                  <span className="text-white text-2xl font-bold">
                    {userData.name.charAt(0).toUpperCase()}
                  </span>
                </div>
                <h3 className="font-semibold text-gray-900">{userData.name}</h3>
                <p className="text-sm text-gray-600">{userData.email}</p>
              </div>
            </Card>
          </div>

          {/* 메인 컨텐츠(오른쪽) */}
          <div className="lg:col-span-3">
            <Card>
              <h2 className="text-lg font-semibold text-gray-900 mb-6">프로필 정보</h2>
              
              <div className="space-y-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">이름</label>
                    <div className="flex items-center px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg">
                      <i className="ri-user-line text-gray-400 mr-2"></i>
                      <span className="text-gray-900">{userData.name}</span>
                    </div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">이메일</label>
                    <div className="flex items-center px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg">
                      <i className="ri-mail-line text-gray-400 mr-2"></i>
                      <span className="text-gray-900">{userData.email}</span>
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}
