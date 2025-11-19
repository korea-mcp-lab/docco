import { useState, useEffect } from 'react';
import { useNavigate, useParams, useLocation } from 'react-router-dom';
import { getMyTeams, type Team as ApiTeam } from '../../api/teams';
import { getDocStatsByCategory, type CategoryStat } from '../../api/docs';
import { getChatRooms, createChatRoom, type ChatRoom } from '../../api/chats';
import { formatTimeAgo } from '../../utils/dateFormat';
import NewChatModal from '../docco/NewChatModal';

interface SidebarProps {
  mode: 'documents' | 'chat';
  onModeChange: (mode: 'documents' | 'chat') => void;
  onDocumentTypeSelect?: (type: string) => void;
  onChatSelect?: (chatId: string) => void;
  onNewChatCreated?: () => void;
  refreshTrigger?: number;
}

export default function Sidebar({ mode, onModeChange, onDocumentTypeSelect, onChatSelect, onNewChatCreated, refreshTrigger }: SidebarProps) {
  const [selectedDocType, setSelectedDocType] = useState('all');
  const [showTeamDropdown, setShowTeamDropdown] = useState(false);
  const [teams, setTeams] = useState<ApiTeam[]>([]);
  const [loading, setLoading] = useState(true);
  const [categoryStats, setCategoryStats] = useState<CategoryStat[]>([]);
  const [chatRooms, setChatRooms] = useState<ChatRoom[]>([]);
  const [loadingChats, setLoadingChats] = useState(false);
  const [showNewChatModal, setShowNewChatModal] = useState(false);
  const [creatingChat, setCreatingChat] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { teamId } = useParams();

  // URL 쿼리 파라미터에서 type과 chat 읽어서 선택된 항목 업데이트
  const params = new URLSearchParams(location.search);
  const currentChatId = params.get('chat');
  
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const typeParam = params.get('type');
    if (typeParam) {
      setSelectedDocType(typeParam);
    }
  }, [location.search]);

  // 팀 목록 가져오기
  useEffect(() => {
    const fetchTeams = async () => {
      try {
        setLoading(true);
        const data = await getMyTeams();
        setTeams(data);
      } catch (error) {
        console.error('팀 목록을 불러오는데 실패했습니다:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchTeams();
  }, []);

  // 카테고리별 문서 통계 가져오기
  useEffect(() => {
    const fetchCategoryStats = async () => {
      if (!teamId) return;

      try {
        const stats = await getDocStatsByCategory(Number(teamId));
        setCategoryStats(stats);
      } catch (error) {
        console.error('카테고리별 통계 조회 실패:', error);
      }
    };

    fetchCategoryStats();
  }, [teamId]);

  // 채팅방 목록 가져오기
  useEffect(() => {
    const fetchChatRooms = async () => {
      if (!teamId || mode !== 'chat') return;

      try {
        setLoadingChats(true);
        const rooms = await getChatRooms(Number(teamId));
        setChatRooms(rooms);
      } catch (error) {
        console.error('채팅방 목록 조회 실패:', error);
      } finally {
        setLoadingChats(false);
      }
    };

    fetchChatRooms();
  }, [teamId, mode, refreshTrigger]);

  // 현재 선택된 팀
  const currentTeam = teams.find(team => String(team.id) === teamId) || teams[0];

  const handleTeamChange = (newTeamId: number) => {
    navigate(`/docco/${newTeamId}`);
    setShowTeamDropdown(false);
  };

  // 새 채팅 생성
  const handleCreateNewChat = async (title: string) => {
    if (!teamId) return;

    try {
      setCreatingChat(true);
      const newChat = await createChatRoom(Number(teamId), title);
      
      // 새 채팅방으로 이동
      navigate(`/docco/${teamId}?chat=${newChat.id}`);
      onChatSelect?.(String(newChat.id));
      
      // 모달 닫기
      setShowNewChatModal(false);
      
      // 채팅방 목록 새로고침
      const rooms = await getChatRooms(Number(teamId));
      setChatRooms(rooms);
      
      // 부모 컴포넌트에 알림
      onNewChatCreated?.();
    } catch (error) {
      console.error('채팅방 생성 실패:', error);
      alert('채팅방 생성에 실패했습니다. 다시 시도해주세요.');
    } finally {
      setCreatingChat(false);
    }
  };

  // 카테고리별 문서 개수 가져오기
  const getCategoryCount = (category: string): number => {
    const stat = categoryStats.find(s => s.category === category);
    return stat ? stat.count : 0;
  };

  // 전체 문서 개수
  const totalDocs = categoryStats.reduce((sum, stat) => sum + stat.count, 0);
  
  // 문서 분류 데이터 (실제 개수 반영)
  const documentTypes = [
    { id: 'all', name: '전체 문서', icon: 'ri-file-list-3-line', count: totalDocs },
    { id: 'meeting', name: '회의록', icon: 'ri-team-line', count: getCategoryCount('meeting') },
    { id: 'retrospective', name: '회고록', icon: 'ri-feedback-line', count: getCategoryCount('retrospective') },
    { id: 'guide', name: '가이드 문서', icon: 'ri-guide-line', count: getCategoryCount('guide') },
    { id: 'technical', name: '기술 문서', icon: 'ri-code-box-line', count: getCategoryCount('technical') },
    { id: 'spec', name: '스펙 문서', icon: 'ri-file-chart-line', count: getCategoryCount('spec') },
  ];

  return (
    <div className="w-64 bg-white border-r border-gray-200 h-full flex flex-col">
      {/* 팀 선택 드롭다운 */}
      <div className="p-4 border-b border-gray-200">
        <div className="relative">
          <button
            onClick={() => setShowTeamDropdown(!showTeamDropdown)}
            className="w-full flex items-center justify-between px-3 py-2 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer border border-gray-200"
            disabled={loading || teams.length === 0}
          >
            <div className="flex flex-col items-start">
              {loading ? (
                <>
                  <span className="text-sm font-semibold text-gray-900">로딩 중...</span>
                  <span className="text-xs text-gray-500">팀 정보를 불러오는 중입니다</span>
                </>
              ) : currentTeam ? (
                <>
                  <span className="text-sm font-semibold text-gray-900">{currentTeam.projectName}</span>
                  <span className="text-xs text-gray-500">{currentTeam.teamCode}</span>
                </>
              ) : (
                <>
                  <span className="text-sm font-semibold text-gray-900">팀 없음</span>
                  <span className="text-xs text-gray-500">팀을 생성해주세요</span>
                </>
              )}
            </div>
            <i className={`${showTeamDropdown ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'} text-gray-500`}></i>
          </button>

          {showTeamDropdown && (
            <>
              {/* 배경 클릭 시 닫기 */}
              <div 
                className="fixed inset-0 z-40" 
                onClick={() => setShowTeamDropdown(false)}
              />
              
              {/* 드롭다운 메뉴 */}
              <div className="absolute left-0 right-0 mt-2 mx-4 bg-white rounded-lg shadow-lg border border-gray-200 py-2 z-50">
                {/* 팀 전환 헤더 */}
                <div className="px-3 py-2 border-b border-gray-100">
                  <p className="text-xs font-medium text-gray-500">팀 전환</p>
                </div>
                
                {/* 팀 목록 */}
                <div className="max-h-[240px] overflow-y-auto">
                  {teams.length === 0 ? (
                    <div className="px-3 py-4 text-center text-sm text-gray-500">
                      팀이 없습니다
                    </div>
                  ) : (
                    teams.map((team) => (
                      <button
                        key={team.id}
                        onClick={() => handleTeamChange(team.id)}
                        className={`w-full px-3 py-3 text-left hover:bg-gray-50 transition-colors cursor-pointer flex items-center justify-between ${
                          String(team.id) === teamId ? 'bg-primary/10' : ''
                        }`}
                      >
                        <div className="flex flex-col">
                          <span className="text-sm font-semibold text-gray-900">{team.projectName}</span>
                          <span className="text-xs text-gray-500">{team.teamCode}</span>
                        </div>
                        {String(team.id) === teamId && (
                          <i className="ri-check-line text-primary text-lg"></i>
                        )}
                      </button>
                    ))
                  )}
                </div>

                {/* 팀 관리 푸터 */}
                <div className="px-3 py-2 border-t border-gray-100">
                  <button
                    onClick={() => {
                      setShowTeamDropdown(false);
                      navigate(`/team-settings/${teamId}`);
                    }}
                    className="w-full px-2 py-2 text-left text-sm text-gray-700 hover:bg-gray-50 rounded cursor-pointer flex items-center"
                  >
                    <i className="ri-settings-3-line mr-2"></i>
                    팀 설정
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      {/* 토글 영역 */}
      <div className="p-4 border-b border-gray-200">
        <div className="flex bg-gray-100 rounded-lg p-1">
          <button
            onClick={() => {
              onModeChange('documents');
              navigate(`/docco/${teamId}`);
            }}
            className={`flex-1 px-3 py-2 text-sm font-medium rounded-md transition-colors cursor-pointer ${
              mode === 'documents' 
                ? 'bg-white text-primary shadow-sm' 
                : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <i className="ri-file-text-line mr-2"></i>
            문서
          </button>
          <button
            onClick={() => {
              onModeChange('chat');
              navigate(`/docco/${teamId}?chat`);
            }}
            className={`flex-1 px-3 py-2 text-sm font-medium rounded-md transition-colors cursor-pointer ${
              mode === 'chat' 
                ? 'bg-white text-primary shadow-sm' 
                : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <i className="ri-chat-3-line mr-2"></i>
            채팅
          </button>
        </div>
      </div>

      {/* 콘텐츠 영역(목록) */}
      <div className="flex-1 overflow-y-auto">
        {mode === 'documents' ? (
          // 문서 목록
          <div className="p-4">
            <h3 className="text-sm font-semibold text-gray-900 mb-3">문서 분류</h3>
            <nav className="space-y-1">
              {documentTypes.map((type) => (
                <button
                  key={type.id}
                  onClick={() => {
                    setSelectedDocType(type.id);
                    onDocumentTypeSelect?.(type.id);
                    // URL 업데이트
                    if (type.id === 'all') {
                      navigate(`/docco/${teamId}`);
                    } else {
                      navigate(`/docco/${teamId}?type=${type.id}`);
                    }
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 text-sm rounded-lg transition-colors cursor-pointer ${
                    selectedDocType === type.id
                      ? 'bg-primary/10 text-primary'
                      : 'text-gray-700 hover:bg-gray-100'
                  }`}
                >
                  <div className="flex items-center">
                    <i className={`${type.icon} mr-3 text-base`}></i>
                    <span>{type.name}</span>
                  </div>
                  <span className="text-xs text-gray-600">
                    {type.count}
                  </span>
                </button>
              ))}
            </nav>
          </div>
        ) : (
          <div className="p-4">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-gray-900">채팅 기록</h3>
              <button 
                onClick={() => setShowNewChatModal(true)}
                className="p-1 text-gray-400 hover:text-gray-600 cursor-pointer transition-colors"
                title="새 채팅 시작"
              >
                <i className="ri-add-line text-base"></i>
              </button>
            </div>
            {loadingChats ? (
              <div className="flex items-center justify-center py-8">
                <div className="text-sm text-gray-500">로딩 중...</div>
              </div>
            ) : chatRooms.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <i className="ri-chat-off-line text-4xl text-gray-300 mb-2"></i>
                <p className="text-sm text-gray-500">채팅 기록이 없습니다</p>
              </div>
            ) : (
              <div className="space-y-2">
                {chatRooms.map((chat) => {
                  const isSelected = currentChatId === String(chat.id);
                  return (
                    <button
                      key={chat.id}
                      onClick={() => {
                        onChatSelect?.(String(chat.id));
                        navigate(`/docco/${teamId}?chat=${chat.id}`);
                      }}
                      className={`w-full p-3 text-left rounded-lg transition-colors cursor-pointer ${
                        isSelected
                          ? 'bg-primary/10 hover:bg-primary/15'
                          : 'bg-white hover:bg-gray-50 hover:border-gray-200'
                      }`}
                    >
                      <div className={`text-sm font-medium mb-1 line-clamp-2 ${
                        isSelected ? 'text-primary' : 'text-gray-900'
                      }`}>
                        {chat.title}
                      </div>
                      <div className='text-xs text-gray-500'>
                        {formatTimeAgo(chat.created_at)}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* 새 채팅 생성 모달 */}
      <NewChatModal
        isOpen={showNewChatModal}
        onClose={() => setShowNewChatModal(false)}
        onSubmit={handleCreateNewChat}
        isLoading={creatingChat}
      />
    </div>
  );
}
