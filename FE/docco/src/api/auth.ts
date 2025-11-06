import apiClient from './config';

export interface LoginResponse {
  access_token: string;
  token_type: string;
}

// 토큰 저장 함수
export const setToken = (token: string): void => {
  localStorage.setItem('access_token', token);
};

// 토큰 가져오기 함수
export const getToken = (): string | null => {
  return localStorage.getItem('access_token');
};

// 토큰 삭제 함수
export const removeToken = (): void => {
  localStorage.removeItem('access_token');
};

// SSAFY 로그인 - OAuth 리다이렉트 방식
export const ssafyLogin = (): void => {
  window.location.href = 'https://k13a404.p.ssafy.io/api/v1/auths/login';
};

// 로그아웃
export const logout = async () => {
  try {
    // 백엔드에 로그아웃 요청
    await apiClient.post('/api/v1/auths/logout');
  } catch (error) {
    console.error('Logout error:', error);
  } finally {
    // 토큰 삭제 및 로그인 페이지로 이동
    removeToken();
    window.location.href = '/';
  }
};