import { useState } from 'react';
import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import Button from '../components/common/Button';
import Input from '../components/common/Input';
import { getServiceInfo } from '../utils/serviceUtils';

export default function Profile() {
  // 탭 상태 관리
  const [activeTab, setActiveTab] = useState('profile');
  const tabs = [
    { id: 'profile', name: '프로필', icon: 'ri-user-line' },
    { id: 'team', name: '팀 설정', icon: 'ri-team-line' }
  ];
  // 사용자 데이터 (예시)
  const userData = {
    name: '김개발',
    email: 'kim.dev@example.com'
  };
  // 팀 및 통합 설정 데이터 (예시)
  const [teamData, setTeamData] = useState({
    teamName: '한국MCP연구소',
    projectName: 'DocCo',
    description: 'MCP & RAG 기술 기반의 프로젝트 문서 정리 및 코드 생성 Agent',
    members: [
      { id: 1, name: '김개발', email: 'kim.dev@example.com' },
      { id: 2, name: '이디자인', email: 'lee.design@example.com' },
      { id: 3, name: '박백엔드', email: 'park.backend@example.com' },
      { id: 4, name: '최프론트', email: 'choi.frontend@example.com' }
    ]
  });
  // 외부 서비스 통합 상태 (예시)
  const [integrations, setIntegrations] = useState({
    notion: {
      connected: true,
      token: 'secret_••••••••••••••••',
      lastSync: '2024-01-15 14:30'
    },
    gitlab: {
      connected: false,
      token: '',
      lastSync: null
    },
    jira: {
      connected: true,
      token: 'AQABAAEAAAD••••••••••••••••',
      lastSync: '2024-01-15 09:15'
    }
  });

  // 외부 서비스 토큰 입력 상태
  const [connectingService, setConnectingService] = useState<string | null>(null);
  const [tokenInputs, setTokenInputs] = useState({
    notion: '',
    gitlab: '',
    jira: ''
  });

  // 팀 정보 입력 핸들러
  const handleTeamInputChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setTeamData({
      ...teamData,
      [e.target.name]: e.target.value
    });
  };

  // 외부 서비스 연동 핸들러
  const handleIntegrationConnect = (service: string) => {
    setConnectingService(service);
  };
  // 토큰 입력 핸들러
  const handleTokenInputChange = (service: string, value: string) => {
    setTokenInputs({
      ...tokenInputs,
      [service]: value
    });
  };
  // 토큰 제출 핸들러
  const handleTokenSubmit = (service: string) => {
    const token = tokenInputs[service as keyof typeof tokenInputs];
    if (token.trim()) {
      setIntegrations({
        ...integrations,
        [service]: {
          ...integrations[service as keyof typeof integrations],
          connected: true,
          token: token.substring(0, 10) + '••••••••••••••••',
          lastSync: new Date().toLocaleString('ko-KR', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
          })
        }
      });
      setTokenInputs({
        ...tokenInputs,
        [service]: ''
      });
      setConnectingService(null);
    }
  };
  // 연결 취소 핸들러
  const handleCancelConnection = () => {
    setConnectingService(null);
    setTokenInputs({
      notion: '',
      gitlab: '',
      jira: ''
    });
  };
  // 연결 해제 핸들러
  const handleIntegrationDisconnect = (service: string) => {
    setIntegrations({
      ...integrations,
      [service]: {
        ...integrations[service as keyof typeof integrations],
        connected: false,
        token: ''
      }
    });
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <Header 
        user={userData}
        onProfileClick={() => {}}
        onLogout={() => {}}
      />
      
      {/* 마이페이지 헤더 */}
      <div className="max-w-6xl mx-auto p-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">마이페이지</h1>
          <p className="text-gray-600 mt-1">계정 정보와 설정을 관리하세요</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* 사이드탭(왼쪽) */}
          <div className="lg:col-span-1">
            {/* 프로필 카드 */}
            <Card>
              <div className="text-center mb-6">
                <div className="w-20 h-20 bg-primary rounded-full flex items-center justify-center mx-auto mb-4">
                  <span className="text-white text-2xl font-bold">
                    {userData.name.charAt(0).toUpperCase()}
                  </span>
                </div>
                <h3 className="font-semibold text-gray-900">{userData.name}</h3>
                <p className="text-sm text-gray-600">{userData.email}</p>
              </div>
              
              {/* 탭 네비게이션 */}
              <nav className="space-y-1">
                {tabs.map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`w-full flex items-center px-3 py-2 text-sm rounded-lg transition-colors cursor-pointer ${
                      activeTab === tab.id
                        ? 'bg-primary/10 text-primary'
                        : 'text-gray-700 hover:bg-gray-100'
                    }`}
                  >
                    <i className={`${tab.icon} mr-3`}></i>
                    {tab.name}
                  </button>
                ))}
              </nav>
            </Card>
          </div>

          {/* 메인 컨텐츠(오른쪽) */}
          <div className="lg:col-span-3">
            {/* 프로필 */}
            {activeTab === 'profile' && (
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
            )}

            {/* 팀 설정 */}
            {activeTab === 'team' && (
              <div className="space-y-6">
                {/* 팀 정보 */}
                <Card>
                  <h2 className="text-lg font-semibold text-gray-900 mb-6">팀 정보</h2>
                  
                  <form className="space-y-6">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                      <Input
                        label="팀 이름"
                        name="teamName"
                        value={teamData.teamName}
                        onChange={handleTeamInputChange}
                        icon="ri-team-line"
                      />
                      
                      <Input
                        label="프로젝트 이름"
                        name="projectName"
                        value={teamData.projectName}
                        onChange={handleTeamInputChange}
                        icon="ri-folder-line"
                      />
                    </div>
                    
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">프로젝트 설명</label>
                      <textarea
                        name="description"
                        value={teamData.description}
                        onChange={handleTeamInputChange}
                        rows={3}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
                        placeholder="프로젝트에 대한 간단한 설명을 입력하세요"
                      />
                    </div>
                    
                    <div className="flex justify-end space-x-4">
                      <Button variant="outline">취소</Button>
                      <Button>저장</Button>
                    </div>
                  </form>
                </Card>

                {/* 팀원 관리 */}
                <Card>
                  <div className="flex items-center justify-between mb-6">
                    <h2 className="text-lg font-semibold text-gray-900">팀원 관리</h2>
                    <Button size="sm">
                      <i className="ri-add-line mr-2"></i>
                      팀원 초대
                    </Button>
                  </div>
                  
                  <div className="space-y-4">
                    {teamData.members.map((member) => (
                      <div key={member.id} className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                        <div className="flex items-center space-x-4">
                          <div className="w-10 h-10 bg-primary rounded-full flex items-center justify-center">
                            <span className="text-white text-sm font-medium">
                              {member.name.charAt(0).toUpperCase()}
                            </span>
                          </div>
                          <div>
                            <p className="font-medium text-gray-900">{member.name}</p>
                            <p className="text-sm text-gray-500">{member.email}</p>
                          </div>
                        </div>
                        <Button variant="ghost" size="sm">
                          <span className="text-red-600">삭제</span>
                        </Button>
                      </div>
                    ))}
                  </div>
                </Card>

                {/* 외부 서비스 연동 */}
                <Card>
                  <h2 className="text-lg font-semibold text-gray-900 mb-6">외부 서비스 연동</h2>
                  
                  <div className="space-y-6">
                    {Object.entries(integrations).map(([service, config]) => {
                      const serviceInfo = getServiceInfo(service);
                      return (
                        <div key={service}>
                          <div className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                            <div className="flex items-center space-x-4">
                              <div className={`w-12 h-12 ${serviceInfo.bgColor} rounded-lg flex items-center justify-center`}>
                                <i className={`${serviceInfo.icon} text-white text-xl`}></i>
                              </div>
                              <div>
                                <h3 className="font-medium text-gray-900">{serviceInfo.name}</h3>
                                <p className="text-sm text-gray-600">{serviceInfo.description}</p>
                                {config.connected && config.lastSync && (
                                  <p className="text-xs text-gray-500">마지막 동기화: {config.lastSync}</p>
                                )}
                              </div>
                            </div>
                            <div className="flex items-center space-x-3">
                              {config.connected ? (
                                <>
                                  <span className="px-2 py-1 text-xs bg-green-100 text-green-800 rounded-full">연결됨</span>
                                  <Button variant="outline" size="sm" onClick={() => handleIntegrationDisconnect(service)}>
                                    연결 해제
                                  </Button>
                                </>
                              ) : (
                                <Button size="sm" onClick={() => handleIntegrationConnect(service)}>
                                  연결하기
                                </Button>
                              )}
                            </div>
                          </div>
                          
                          {/* 토큰 입력 영역 */}
                          {connectingService === service && (
                            <div className="mt-4 p-4 bg-primary/10 rounded-lg">
                              <h4 className="text-sm font-medium text-primary mb-3">
                                {serviceInfo.name} API 토큰 입력
                              </h4>
                              <div className="space-y-3">
                                <Input
                                  placeholder={serviceInfo.placeholder}
                                  value={tokenInputs[service as keyof typeof tokenInputs]}
                                  onChange={(e) => handleTokenInputChange(service, e.target.value)}
                                  icon="ri-key-line"
                                />
                                <div className="flex justify-end space-x-2">
                                  <Button variant="outline" size="sm" onClick={handleCancelConnection}>
                                    취소
                                  </Button>
                                  <Button size="sm" onClick={() => handleTokenSubmit(service)}>
                                    연결
                                  </Button>
                                </div>
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  <div className="mt-6 p-4 bg-primary/10 rounded-lg">
                    <div className="flex items-start space-x-3">
                      <i className="ri-information-line text-primary mt-0.5"></i>
                      <div>
                        <h4 className="text-sm font-medium text-primary">연동 안내</h4>
                        <p className="text-sm text-primary mt-1">
                          외부 서비스 연동을 통해 문서를 자동으로 동기화하고 프로젝트 관리를 효율적으로 할 수 있습니다.<br />
                          각 서비스의 API 토큰이 필요하며, 연결 후 자동으로 데이터가 동기화됩니다.
                        </p>
                      </div>
                    </div>
                  </div>
                </Card>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
