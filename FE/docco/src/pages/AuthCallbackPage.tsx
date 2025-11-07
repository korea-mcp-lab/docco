import { useEffect, useState, useRef } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { setToken } from '../api/auth';

export default function AuthCallbackPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const hasProcessed = useRef(false);

  useEffect(() => {
    // 이미 처리했으면 무시 (중복 실행 방지)
    if (hasProcessed.current) return;
    hasProcessed.current = true;

    const handleCallback = async () => {
      try {
        // URL에서 토큰 파라미터 가져오기
        const accessToken = searchParams.get('token');
        
        if (!accessToken) {
          throw new Error('토큰을 받지 못했습니다.');
        }

        // 토큰 저장
        setToken(accessToken);

        // 로그인 전 pending 상태였던 초대 코드 확인
        let pendingInviteCode = localStorage.getItem('pendingInviteCode');
        let pendingInviteCodeTime = localStorage.getItem('pendingInviteCodeTime');
        
        // localStorage에 없으면 sessionStorage에서 확인
        if (!pendingInviteCode) {
          pendingInviteCode = sessionStorage.getItem('pendingInviteCode');
          pendingInviteCodeTime = sessionStorage.getItem('pendingInviteCodeTime');
        }
        
        // 초대 코드가 있고, 5분 이내에 저장된 것만 유효
        const isInviteCodeValid = pendingInviteCode && pendingInviteCodeTime && 
          (Date.now() - parseInt(pendingInviteCodeTime)) < 5 * 60 * 1000;
        
        if (isInviteCodeValid) {
          // 초대 코드가 있으면 해당 페이지로 리다이렉트
          navigate(`/teams/join/${pendingInviteCode}`, { replace: true });
          
          // 리다이렉트 후 storage cleanup
          setTimeout(() => {
            localStorage.removeItem('pendingInviteCode');
            localStorage.removeItem('pendingInviteCodeTime');
            sessionStorage.removeItem('pendingInviteCode');
            sessionStorage.removeItem('pendingInviteCodeTime');
          }, 100);
        } else {
          // 초대 코드가 없거나 만료되었으면 정리하고 팀 페이지로 리다이렉트
          if (pendingInviteCode) {
            localStorage.removeItem('pendingInviteCode');
            localStorage.removeItem('pendingInviteCodeTime');
            sessionStorage.removeItem('pendingInviteCode');
            sessionStorage.removeItem('pendingInviteCodeTime');
          }
          navigate('/teams', { replace: true });
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : '로그인 처리 중 오류가 발생했습니다.');
        
        // 3초 후 로그인 페이지로 리다이렉트
        setTimeout(() => {
          navigate('/', { replace: true });
        }, 3000);
      }
    };

    handleCallback();
  }, [navigate, searchParams]);

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="text-red-500 text-xl mb-4">
            <i className="ri-error-warning-line text-4xl mb-2"></i>
            <p>{error}</p>
          </div>
          <p className="text-gray-600">잠시 후 로그인 페이지로 이동합니다...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="text-center">
        <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-primary mx-auto mb-4"></div>
        <p className="text-gray-600 text-lg">로그인 처리 중...</p>
      </div>
    </div>
  );
}
