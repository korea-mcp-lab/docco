import apiClient from './config';

// 채팅방 인터페이스
export interface ChatRoom {
  id: number;
  team_id: number;
  title: string;
  created_at: string;
}

// 채팅 메시지 인터페이스
export interface ChatMessage {
  id: number;
  chat_room_id: number;
  content: string;
  role: string;
  created_at: string;
}

// 채팅방 목록 응답 인터페이스
export interface ChatRoomsResponse {
  status: string;
  data: ChatRoom[];
}

// 채팅 메시지 응답 인터페이스
export interface ChatMessagesResponse {
  status: string;
  data: ChatMessage[];
}

// 채팅방 목록 조회
export const getChatRooms = async (teamId: number): Promise<ChatRoom[]> => {
  try {
    const response = await apiClient.get<ChatRoomsResponse>(
      `/api/v1/chats/list?team_id=${teamId}`
    );
    return response.data.data;
  } catch (error) {
    console.error('채팅방 목록 조회 실패:', error);
    return [];
  }
};

// 채팅 메시지 조회
export const getChatMessages = async (chatRoomId: number): Promise<ChatMessage[]> => {
  try {
    const response = await apiClient.get<ChatMessagesResponse>(
      `/api/v1/chats/${chatRoomId}/messages`
    );
    return response.data.data;
  } catch (error) {
    console.error('채팅 메시지 조회 실패:', error);
    return [];
  }
};

// 채팅 메시지 전송 요청 인터페이스
export interface SendChatMessageRequest {
  content: string;
}

// 채팅 메시지 전송 응답 인터페이스
export interface SendChatMessageResponse {
  status: string;
  data: {
    page_id: number;
    stream_url: string;
    chat_id: number;
  };
}

// 채팅 메시지 전송
export const sendChatMessage = async (
  chatRoomId: number,
  content: string
): Promise<SendChatMessageResponse['data']> => {
  try {
    const response = await apiClient.post<SendChatMessageResponse>(
      `/api/v1/chats/stream/${chatRoomId}/messages`,
      { content }
    );
    console.log(response.data.data)
    return response.data.data;
  } catch (error) {
    console.error('채팅 메시지 전송 실패:', error);
    throw error;
  }
};

// 새 채팅방 생성 요청 인터페이스
export interface CreateChatRoomRequest {
  team_id: number;
  title: string;
}

// 새 채팅방 생성 응답 인터페이스
export interface CreateChatRoomResponse {
  status: string;
  data: {
    team_id: number;
    title: string;
    created_at: string;
    id: number;
  };
}

// 새 채팅방 생성
export const createChatRoom = async (
  teamId: number,
  title: string
): Promise<CreateChatRoomResponse['data']> => {
  try {
    const response = await apiClient.post<CreateChatRoomResponse>(
      '/api/v1/chats/',
      { team_id: teamId, title }
    );
    return response.data.data;
  } catch (error) {
    console.error('채팅방 생성 실패:', error);
    throw error;
  }
};
