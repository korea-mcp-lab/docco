import apiClient from './config';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user?: {
    id: number;
    email: string;
    name?: string;
  };
}

// SSAFY 로그인 - OAuth 리다이렉트 방식
export const ssafyLogin = (): void => {
  window.location.href = `${API_BASE_URL}/api/v1/auths/login`;
};

// 일반 로그인 API (필요한 경우)
export const login = async (email: string, password: string): Promise<LoginResponse> => {
  try {
    const response = await apiClient.post<LoginResponse>('/api/v1/auths/login', {
      email,
      password,
    });
    return response.data;
  } catch (error) {
    console.error('Login error:', error);
    throw error;
  }
};

// 로그아웃
export const logout = async () => {
  try {
    // 백엔드에 로그아웃 요청 (Cookie 삭제)
    await apiClient.post('/api/v1/auths/logout');
    window.location.href = '/';
  } catch (error) {
    console.error('Logout error:', error);
    // 에러가 발생해도 로그인 페이지로 이동
    window.location.href = '/';
  }
};
