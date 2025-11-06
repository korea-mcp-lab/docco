import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { setToken } from '../api/auth';

export default function AuthCallbackPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const handleCallback = async () => {
      try {
        // URL에서 토큰 파라미터 가져오기
        const accessToken = searchParams.get('token');
        
        if (!accessToken) {
          throw new Error('토큰을 받지 못했습니다.');
        }

        // 토큰 저장
        setToken(accessToken);

        // 팀 페이지로 리다이렉트
        navigate('/teams', { replace: true });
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
