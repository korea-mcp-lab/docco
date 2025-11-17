import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '../common/Button';
import logoImg from '../../assets/logo.png';
import { logout, ssafyLogin } from '../../api/auth';
import { useAuthStore } from '../../store/useAuthStore';

interface HeaderProps {
  teamId?: string | number;
}

export default function Header({ teamId }: HeaderProps) {
  const [showDropdown, setShowDropdown] = useState(false);
  const user = useAuthStore((state) => state.user);
  const clearUser = useAuthStore((state) => state.clearUser);
  const navigate = useNavigate();

  const handleLogoClick = () => {
    if (teamId) {
      navigate(`/docco/${teamId}`);
    } else {
      navigate('/teams');
    }
  }

  const handleProfileClick = () => {
    navigate('/profile');
    setShowDropdown(false);
  };

  const handleLogout = () => {
    setShowDropdown(false);
    
    // 1. 즉시 UI 상태 정리
    clearUser();
    
    // 2. 백엔드 로그아웃 (비동기, 기다리지 않음)
    logout().catch(err => console.error('로그아웃 실패:', err));
    
    // 3. 즉시 홈페이지로 이동
    navigate('/', { replace: true });
  };

  return (
    <header className="bg-white border-b border-gray-200 px-8 py-3">
      {/* 로고 영역 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-2 cursor-pointer" onClick={handleLogoClick}>
          <img src={logoImg} alt="DocCo Logo" className="w-4 h-auto" />
          <h1 className="text-xl font-bold text-primary">
            DocCo
          </h1>
        </div>
        
        <div className="flex items-center space-x-4">
          {user ? (
            <div className="relative">
              <button
                onClick={() => setShowDropdown(!showDropdown)}
                className="flex items-center space-x-2 p-2 rounded-lg hover:bg-gray-100 cursor-pointer"
              >
                <div className="w-8 h-8 bg-primary rounded-full flex items-center justify-center">
                  <span className="text-white text-sm font-medium">
                    {user.name.charAt(0).toUpperCase()}
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-700">{user.name}</span>
                <i className={`${showDropdown ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'} text-gray-400`}></i>
              </button>
              
              {showDropdown && (
                <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg border border-gray-200 py-1 z-50">
                  <button
                    onClick={handleProfileClick}
                    className="w-full px-4 py-2 text-left text-sm text-gray-700 hover:bg-gray-100 cursor-pointer"
                  >
                    <i className="ri-user-line mr-2"></i>
                    마이페이지
                  </button>
                  <button
                    onClick={handleLogout}
                    className="w-full px-4 py-2 text-left text-sm text-gray-700 hover:bg-gray-100 cursor-pointer"
                  >
                    <i className="ri-logout-box-line mr-2"></i>
                    로그아웃
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Button size="sm" onClick={ssafyLogin}>
              로그인
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
