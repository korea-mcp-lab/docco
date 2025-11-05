import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import CreateTeamModal from '../components/teams/CreateTeamModal';
import TeamCreatedModal from '../components/teams/TeamCreatedModal';
import type { TeamFormData } from '../components/teams/CreateTeamModal';

interface Team {
  id: string;
  name: string;
  project: string;
  description: string;
  memberCount: number;
  duration: string;
  status: '활성' | '비활성';
  role: 'Developer' | 'Lead Developer' | 'Member' | 'Collaborator';
  roleColor: string;
}

export default function TeamsPage() {
  const navigate = useNavigate();
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isSuccessModalOpen, setIsSuccessModalOpen] = useState(false);
  const [newTeamCode, setNewTeamCode] = useState('');
  const [newTeamId, setNewTeamId] = useState('');

  const user = {
    name: '김개발',
    avatar: ''
  };

  // 샘플 팀 데이터
  const teams: Team[] = [
    {
      id: '1',
      name: 'Frontend Team',
      project: 'DocAgent 프로젝트',
      description: 'React 기반 문서 관리 시스템 개발',
      memberCount: 5,
      duration: '2시간 전',
      status: '활성',
      role: 'Developer',
      roleColor: 'bg-blue-100 text-blue-700'
    },
    {
      id: '2',
      name: 'Backend Team',
      project: 'API 서버 개발',
      description: 'Node.js 기반 RESTful API 서버 구축',
      memberCount: 4,
      duration: '1일 전',
      status: '활성',
      role: 'Lead Developer',
      roleColor: 'bg-purple-100 text-purple-700'
    },
    {
      id: '3',
      name: 'DevOps Team',
      project: '인프라 구축',
      description: 'AWS 기반 클라우드 인프라 설계 및 구축',
      memberCount: 3,
      duration: '3일 전',
      status: '비활성',
      role: 'Member',
      roleColor: 'bg-green-100 text-green-700'
    },
    {
      id: '4',
      name: 'Design Team',
      project: 'UI/UX 디자인',
      description: '사용자 경험 개선을 위한 디자인 시스템 구축',
      memberCount: 6,
      duration: '5일 전',
      status: '활성',
      role: 'Collaborator',
      roleColor: 'bg-orange-100 text-orange-700'
    }
  ];

  const handleTeamClick = (teamId: string) => {
    navigate(`/docco/${teamId}`);
  };

  const handleCreateTeam = () => {
    setIsCreateModalOpen(true);
  };

  const handleCloseModal = () => {
    setIsCreateModalOpen(false);
  };

  const handleSubmitTeam = (teamData: TeamFormData) => {
    // TODO: API 호출하여 팀 생성
    console.log('팀 생성:', teamData);
    
    // 임시 팀 코드 생성 (실제로는 서버에서 받아옴)
    const generatedTeamCode = Math.random().toString(36).substring(2, 8).toUpperCase();
    const generatedTeamId = Math.random().toString(36).substring(2, 10);
    
    setNewTeamCode(generatedTeamCode);
    setNewTeamId(generatedTeamId);
    setIsCreateModalOpen(false);
    setIsSuccessModalOpen(true);
  };

  const handleCloseSuccessModal = () => {
    setIsSuccessModalOpen(false);
    // 팀 목록을 갱신할 수도 있음
  };

  const handleGoToDashboard = () => {
    setIsSuccessModalOpen(false);
    navigate(`/docco/${newTeamId}`);
  };

  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      <Header 
        user={user}
        onProfileClick={() => navigate('/profile')}
        onLogout={() => navigate('/')}
      />
      
      <main className="flex-1 px-8 py-12">
        <div className="max-w-7xl mx-auto">
          {/* 팀 선택 헤더 영역 */}
          <div className="text-center mb-12">
            <h1 className="text-3xl font-bold text-gray-900 mb-3">팀 선택</h1>
            <p className="text-gray-600 text-lg">
              참여 중인 팀을 선택하여 프로젝트 대시보드로 이동하세요
            </p>
          </div>

          {/* 팀 카드 그리드 */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {/* 새 팀 만들기 카드 */}
            <Card 
              className="flex flex-col items-center justify-center min-h-[280px] cursor-pointer hover:shadow-lg transition-shadow border-2 border-dashed border-gray-300 hover:border-primary"
              padding="none"
            >
              <button
                onClick={handleCreateTeam}
                className="flex flex-col items-center justify-center w-full h-full p-6"
              >
                <div className="w-16 h-16 rounded-full bg-gray-100 flex items-center justify-center mb-4">
                  <i className="ri-add-line text-3xl text-gray-400"></i>
                </div>
                <h3 className="text-xl font-bold text-gray-700 mb-2">새 팀 만들기</h3>
                <p className="text-gray-500 text-center">
                  새로운 프로젝트를 시작하세요
                </p>
              </button>
            </Card>

            {/* 팀 카드들 */}
            {teams.map((team) => (
              <Card 
                key={team.id}
                className="flex flex-col min-h-[280px] cursor-pointer hover:shadow-lg transition-all hover:scale-[1.02]"
                padding="none"
                onClick={() => handleTeamClick(team.id)}
              >
                <div className="p-6 flex flex-col h-full">
                  {/* 팀 카드 헤더 */}
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex-1">
                      <h3 className="text-xl font-bold text-gray-900 mb-1">
                        {team.name}
                      </h3>
                      <p className="text-sm text-gray-600">{team.project}</p>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                      team.status === '활성' 
                        ? 'bg-green-100 text-green-700' 
                        : 'bg-gray-100 text-gray-700'
                    }`}>
                      {team.status}
                    </span>
                  </div>

                  {/* 설명 */}
                  <p className="text-gray-600 text-sm mb-4 flex-1">
                    {team.description}
                  </p>

                  {/* 정보 */}
                  <div className="flex items-center gap-4 text-sm text-gray-500">
                    <div className="flex items-center gap-1">
                      <i className="ri-group-line"></i>
                      <span>{team.memberCount}명</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <i className="ri-time-line"></i>
                      <span>{team.duration}</span>
                    </div>
                  </div>

                  {/* 역할 */}
                  {/* <div className="flex items-center justify-between">
                    <span className={`px-3 py-1 rounded-full text-xs font-medium ${team.roleColor}`}>
                      {team.role}
                    </span>
                    <i className="ri-arrow-right-line text-gray-400 text-xl"></i>
                  </div> */}
                </div>
              </Card>
            ))}
          </div>
        </div>
      </main>

      {/* 팀 생성 모달 */}
      <CreateTeamModal 
        isOpen={isCreateModalOpen}
        onClose={handleCloseModal}
        onSubmit={handleSubmitTeam}
      />

      {/* 팀 생성 완료 모달 */}
      <TeamCreatedModal 
        isOpen={isSuccessModalOpen}
        teamCode={newTeamCode}
        onClose={handleCloseSuccessModal}
        onGoToDashboard={handleGoToDashboard}
      />
    </div>
  );
}
