import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuthStore } from '../store/useAuthStore';
import { getTeamByInviteCode, joinTeamByInviteCode, type Team } from '../api/teams';
import { AxiosError } from 'axios';

export default function TeamJoinPage() {
  const { inviteCode } = useParams<{ inviteCode: string }>();
  const navigate = useNavigate();
  const { user, isInitialized } = useAuthStore();

  const [team, setTeam] = useState<Team | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isJoining, setIsJoining] = useState(false);

  useEffect(() => {
    // 인증 초기화가 완료될 때까지 대기
    if (!isInitialized) return;

    // 로그인이 안되어 있으면 랜딩 페이지로 리다이렉트
    if (!user) {
      if (inviteCode) {
        localStorage.setItem('pendingInviteCode', inviteCode);
        localStorage.setItem('pendingInviteCodeTime', Date.now().toString());
      }
      navigate('/', { replace: true });
      return;
    }

    // 로그인이 되어 있으면 팀 정보 가져오기
    const fetchTeamInfo = async () => {
      if (!inviteCode) {
        setError('초대 코드가 유효하지 않습니다.');
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        const teamData = await getTeamByInviteCode(inviteCode);
        setTeam(teamData);
        setError(null);
      } catch (err) {
        console.error('팀 정보 가져오기 실패:', err);
        if (err instanceof AxiosError && err.response?.status === 404) {
          setError('유효하지 않거나 만료된 초대 코드입니다.');
        } else {
          setError('팀 정보를 불러오는데 실패했습니다.');
        }
      } finally {
        setLoading(false);
      }
    };

    fetchTeamInfo();
  }, [inviteCode, user, isInitialized, navigate]);

  const handleJoinTeam = async () => {
    if (!inviteCode || !team) return;

    try {
      setIsJoining(true);
      await joinTeamByInviteCode(inviteCode);
      // 팀 가입 성공 후 팀 페이지로 이동
      navigate('/teams', { replace: true });
    } catch (err) {
      console.error('팀 가입 실패:', err);
      if (err instanceof AxiosError) {
        if (err.response?.status === 400) {
          setError('이미 해당 팀에 가입되어 있습니다.');
        } else if (err.response?.status === 404) {
          setError('유효하지 않거나 만료된 초대 코드입니다.');
        } else {
          setError('팀 가입에 실패했습니다. 다시 시도해주세요.');
        }
      } else {
        setError('팀 가입에 실패했습니다. 다시 시도해주세요.');
      }
    } finally {
      setIsJoining(false);
    }
  };

  const handleCancel = () => {
    navigate('/teams');
  };

  // 로딩 중
  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-purple-50 flex items-center justify-center">
        <div className="bg-white p-8 rounded-lg shadow-lg max-w-md w-full">
          <div className="flex flex-col items-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mb-4"></div>
            <p className="text-gray-600">초대 정보를 확인하는 중...</p>
          </div>
        </div>
      </div>
    );
  }

  // 에러 발생
  if (error || !team) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-purple-50 flex items-center justify-center p-4">
        <div className="bg-white p-8 rounded-lg shadow-lg max-w-md w-full">
          <div className="flex flex-col items-center">
            <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mb-4">
              <svg
                className="w-8 h-8 text-red-600"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </div>
            <h2 className="text-xl font-bold text-gray-800 mb-2">초대 코드 오류</h2>
            <p className="text-gray-600 text-center mb-6">{error}</p>
            <button
              onClick={() => navigate('/teams')}
              className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
            >
              팀 목록으로 돌아가기
            </button>
          </div>
        </div>
      </div>
    );
  }

  // 팀 정보 표시 및 가입 확인
  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-purple-50 flex items-center justify-center p-4">
      <div className="bg-white p-8 rounded-lg shadow-lg max-w-md w-full">
        <div className="text-center mb-6">
          <div className="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <svg
              className="w-8 h-8 text-blue-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"
              />
            </svg>
          </div>
          <h2 className="text-2xl font-bold text-gray-800 mb-2">팀 초대</h2>
          <p className="text-gray-600">다음 팀에 참여하시겠습니까?</p>
        </div>

        <div className="bg-gray-50 rounded-lg p-6 mb-6 space-y-3">
          <div>
            <p className="text-sm text-gray-500 mb-1">팀 코드</p>
            <p className="text-lg font-semibold text-gray-800">{team.teamCode}</p>
          </div>
          <div>
            <p className="text-sm text-gray-500 mb-1">프로젝트명</p>
            <p className="text-lg font-semibold text-gray-800">{team.projectName}</p>
          </div>
          {team.description && (
            <div>
              <p className="text-sm text-gray-500 mb-1">설명</p>
              <p className="text-gray-700">{team.description}</p>
            </div>
          )}
        </div>

        <div className="flex gap-3">
          <button
            onClick={handleCancel}
            disabled={isJoining}
            className="flex-1 px-4 py-3 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors disabled:opacity-50 disabled:cursor-not-allowed font-medium"
          >
            취소
          </button>
          <button
            onClick={handleJoinTeam}
            disabled={isJoining}
            className="flex-1 px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed font-medium flex items-center justify-center"
          >
            {isJoining ? (
              <>
                <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white mr-2"></div>
                참여 중...
              </>
            ) : (
              '확인'
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
