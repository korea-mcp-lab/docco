import apiClient from './config';

// 팀원 인터페이스
export interface TeamMember {
  id: number;              // 사용자 ID
  name: string;            // 사용자 이름
  email: string;           // 이메일
}

// 팀 인터페이스
export interface Team {
  id: number;              // 팀 ID
  teamCode: string;        // 팀 코드 (팀 이름)
  projectName: string;     // 프로젝트 이름
  description: string | null;  // 설명
  inviteCode: string;      // 초대 코드
  created_at: string;     // 생성 시간
  member_count: number;   // 멤버 수
  members: TeamMember[];  // 팀원 목록
}

// 팀 목록 응답 인터페이스
export interface TeamsResponse {
  status: string;
  data: Team[];
}

// 내가 속한 팀 목록 가져오기
export const getMyTeams = async (): Promise<Team[]> => {
  try {
    const response = await apiClient.get<TeamsResponse>('/api/v1/teams/');
    return response.data.data;
  } catch (error) {
    console.error('팀 목록 가져오기 실패:', error);
    throw error;
  }
};

// 팀 생성 요청 인터페이스
export interface CreateTeamRequest {
  teamCode: string;
  projectName: string;
  description?: string;
}

// 팀 생성
export const createTeam = async (
  teamCode: string,
  projectName: string,
  description?: string
): Promise<Team> => {
  try {
    const requestData: CreateTeamRequest = {
      teamCode,
      projectName,
    };
    
    // description이 있으면 추가
    if (description) {
      requestData.description = description;
    }

    const response = await apiClient.post<{ status: string; data: Team }>('/api/v1/teams/', requestData);
    return response.data.data;
  } catch (error) {
    console.error('팀 생성 실패:', error);
    throw error;
  }
};

// 팀 초대 URL 생성 요청 인터페이스
export interface InviteUrlResponse {
  status: string;
  data: {
    inviteUrl: string;
  };
}

// 팀 초대 URL 생성
export const createTeamInviteUrl = async (teamId: number): Promise<string> => {
  try {
    const response = await apiClient.post<InviteUrlResponse>(`/api/v1/teams/${teamId}/invite-url`);
    return response.data.data.inviteUrl;
  } catch (error) {
    console.error('초대 URL 생성 실패:', error);
    throw error;
  }
};

// 팀 초대 URL 재발급
export const updateTeamInviteUrl = async (teamId: number): Promise<string> => {
  try {
    const response = await apiClient.patch<InviteUrlResponse>(`/api/v1/teams/${teamId}/invite-url`);
    return response.data.data.inviteUrl;
  } catch (error) {
    console.error('초대 URL 재발급 실패:', error);
    throw error;
  }
};

// 초대 코드로 팀 정보 조회
export const getTeamByInviteCode = async (inviteCode: string): Promise<Team> => {
  try {
    const response = await apiClient.get<{ status: string; data: Team }>(`/api/v1/teams/join/${inviteCode}`);
    return response.data.data;
  } catch (error) {
    console.error('팀 정보 조회 실패:', error);
    throw error;
  }
};

// 초대 코드로 팀 가입
export const joinTeamByInviteCode = async (inviteCode: string): Promise<Team> => {
  try {
    const response = await apiClient.post<{ status: string; data: Team }>(`/api/v1/teams/join/${inviteCode}`);
    return response.data.data;
  } catch (error) {
    console.error('팀 가입 실패:', error);
    throw error;
  }
};

// 팀 상세 정보 조회
export const getTeamById = async (teamId: number): Promise<Team> => {
  try {
    const response = await apiClient.get<{ status: string; data: Team }>(`/api/v1/teams/${teamId}`);
    console.log('팀 정보 조회 성공:', response.data.data);
    return response.data.data;
  } catch (error) {
    console.error('팀 정보 조회 실패:', error);
    throw error;
  }
};

// 팀 정보 수정 요청 인터페이스
export interface UpdateTeamRequest {
  teamCode?: string;
  projectName?: string;
  description?: string;
}

// 팀 정보 수정
export const updateTeam = async (teamId: number, data: UpdateTeamRequest): Promise<Team> => {
  try {
    const response = await apiClient.patch<{ status: string; data: Team }>(`/api/v1/teams/${teamId}`, data);
    return response.data.data;
  } catch (error) {
    console.error('팀 정보 수정 실패:', error);
    throw error;
  }
};

// 외부 서비스 토큰 타입
export type TokenSource = 'notion' | 'github' | 'mattermost' | 'jira' | 'discord';

// 토큰 조회 응답 인터페이스
export interface TokenResponse {
  has_token: boolean;
  api_token?: string | null;
  project_name?: string | null;
  channel_id?: string | null;
  webhook_url?: string | null;
}

// 토큰 저장/업데이트 요청 인터페이스
export interface SaveTokenRequest {
  api_token?: string;
  project_name?: string;
  channel_id?: string;
  webhook_url?: string;
}

// 토큰 저장/업데이트 응답 인터페이스
export interface SaveTokenResponse {
  message: string;
  team_id: number;
}

// 외부 서비스 토큰 조회
export const getTeamToken = async (teamId: number, source: TokenSource): Promise<TokenResponse> => {
  try {
    const response = await apiClient.get<{ status: string; data: TokenResponse }>(
      `/api/v1/teams/${teamId}/tokens/${source}`
    );
    return response.data.data;
  } catch (error) {
    console.error(`${source} 토큰 조회 실패:`, error);
    throw error;
  }
};

// 외부 서비스 토큰 저장/업데이트
export const saveTeamToken = async (
  teamId: number,
  source: TokenSource,
  data: SaveTokenRequest
): Promise<SaveTokenResponse> => {
  try {
    const response = await apiClient.post<{ status: string; data: SaveTokenResponse }>(
      `/api/v1/teams/${teamId}/tokens/${source}`,
      data
    );
    return response.data.data;
  } catch (error) {
    console.error(`${source} 토큰 저장 실패:`, error);
    throw error;
  }
};

// 팀 탈퇴 응답 인터페이스
export interface LeaveTeamResponse {
  message: string;
  team_id: number;
}

// 팀 탈퇴
export const leaveTeam = async (teamId: number): Promise<LeaveTeamResponse> => {
  try {
    const response = await apiClient.delete<{ status: string; data: LeaveTeamResponse }>(`/api/v1/teams/leave/${teamId}`);
    return response.data.data;
  } catch (error) {
    console.error('팀 탈퇴 실패:', error);
    throw error;
  }
};
