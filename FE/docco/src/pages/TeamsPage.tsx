import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import CreateTeamModal from '../components/teams/CreateTeamModal';
import TeamCreatedModal from '../components/teams/TeamCreatedModal';
import type { TeamFormData } from '../components/teams/CreateTeamModal';
import { getMyTeams, createTeam, createTeamInviteUrl, type Team as ApiTeam } from '../api/teams';
import { formatDateKorean } from '../utils/dateFormat';

export default function TeamsPage() {
  const navigate = useNavigate();
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isSuccessModalOpen, setIsSuccessModalOpen] = useState(false);
  const [inviteUrl, setInviteUrl] = useState('');
  const [newTeamId, setNewTeamId] = useState('');
  const [teams, setTeams] = useState<ApiTeam[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 팀 목록 가져오기
  useEffect(() => {
    const fetchTeams = async () => {
      try {
        setLoading(true);
        const data = await getMyTeams();
        console.log('팀 목록 불러오기 성공:', data);
        setTeams(data);
        setError(null);
      } catch (err) {
        console.error('팀 목록을 불러오는데 실패했습니다:', err);
        setError('팀 목록을 불러오는데 실패했습니다.');
      } finally {
        setLoading(false);
      }
    };

    fetchTeams();
  }, []);

  // 팀 카드 클릭 핸들러
  const handleTeamClick = (teamId: number) => {
    navigate(`/docco/${teamId}`);
  };

  // 새 팀 만들기 핸들러
  const handleCreateTeam = () => {
    setIsCreateModalOpen(true);
  };

  // 새 팀 만들기 모달 닫기 핸들러
  const handleCloseModal = () => {
    setIsCreateModalOpen(false);
  };

  // 새 팀 제출 핸들러
  const handleSubmitTeam = async (teamData: TeamFormData) => {
    try {
      setLoading(true);
      
      // 1. API 호출하여 팀 생성
      const newTeam = await createTeam(
        teamData.teamCode,
        teamData.projectName,
        teamData.description || undefined
      );
      console.log('✅ 팀 생성 완료:', newTeam);
      
      // 2. 팀 생성 후 초대 URL 생성
      try {
        const newInviteUrl = await createTeamInviteUrl(newTeam.id);
        console.log('✅ 초대 URL 생성 완료:', newInviteUrl);
        setInviteUrl(newInviteUrl);
      } catch (inviteError) {
        console.warn('⚠️ 초대 URL 생성 실패 (팀은 생성됨):', inviteError);
        setInviteUrl(''); // 실패 시 빈 문자열
      }
      
      // 3. 성공 모달 표시
      setNewTeamId(String(newTeam.id));
      setIsCreateModalOpen(false);
      setIsSuccessModalOpen(true);
      
      // 4. 팀 목록 새로고침
      const updatedTeams = await getMyTeams();
      setTeams(updatedTeams);
      setError(null);
    } catch (err) {
      console.error('❌ 팀 생성 실패:', err);
      setError('팀 생성에 실패했습니다. 다시 시도해주세요.');
      setIsCreateModalOpen(false);
    } finally {
      setLoading(false);
    }
  };

  // 팀 생성 완료 모달 닫기 핸들러
  const handleCloseSuccessModal = () => {
    setIsSuccessModalOpen(false);
  };

  // 대시보드로 이동 핸들러
  const handleGoToDashboard = () => {
    setIsSuccessModalOpen(false);
    navigate(`/docco/${newTeamId}`);
  };

  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      <Header />
      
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
              className="flex flex-col items-center justify-center min-h-[220px] cursor-pointer hover:shadow-lg transition-shadow border-2 border-dashed border-gray-300 hover:border-primary"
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

            {/* 로딩 상태 */}
            {loading && (
              <div className="col-span-full flex items-center justify-center py-12">
                <i className="ri-loader-4-line animate-spin text-4xl text-primary"></i>
              </div>
            )}

            {/* 에러 상태 */}
            {error && !loading && (
              <div className="col-span-full flex flex-col items-center justify-center py-12">
                <i className="ri-error-warning-line text-4xl text-red-500 mb-2"></i>
                <p className="text-red-600">{error}</p>
              </div>
            )}

            {/* 팀 카드들 */}
            {!loading && !error && teams.map((team) => (
              <Card 
                key={team.id}
                className="flex flex-col min-h-[220px] cursor-pointer hover:shadow-lg transition-all hover:scale-[1.02]"
                padding="none"
                onClick={() => handleTeamClick(team.id)}
              >
                <div className="p-6 flex flex-col h-full">
                  {/* 팀 카드 헤더 */}
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex-1">
                      <h3 className="text-xl font-bold text-gray-900 mb-1">
                        {team.projectName}
                      </h3>
                      <p className="text-md text-gray-600">
                        {team.teamCode}
                      </p>
                    </div>
                    <span className="px-3 py-1 rounded-full text-xs font-medium bg-green-100 text-green-700">
                      활성
                    </span>
                  </div>

                  {/* 설명 */}
                  <p className="text-gray-600 text-sm mb-4 line-clamp-2 flex-1">
                    {team.description || '팀 설명이 없습니다'}
                  </p>

                  {/* 팀 정보 (멤버 수 & 생성일) */}
                  <div className="flex items-center gap-4 text-sm text-gray-500 pt-3">
                    <div className="flex items-center gap-1.5">
                      <i className="ri-team-line text-base"></i>
                      <span>{team.member_count}명</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <i className="ri-calendar-line text-base"></i>
                      <span>
                        {formatDateKorean(team.created_at)}
                      </span>
                    </div>
                  </div>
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
        inviteUrl={inviteUrl}
        onClose={handleCloseSuccessModal}
        onGoToDashboard={handleGoToDashboard}
      />
    </div>
  );
}
