import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import Button from '../components/common/Button';
import Input from '../components/common/Input';
import { getServiceInfo } from '../utils/serviceUtils';
import { getTeamById, leaveTeam, updateTeam, getTeamToken, saveTeamToken, updateTeamInviteUrl } from '../api/teams';
import type { TeamMember, TokenSource } from '../api/teams';
import { formatDateKorean } from '../utils/dateFormat';

export default function TeamSettingsPage() {
  const { teamId } = useParams();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 팀 설정 데이터
  const [teamData, setTeamData] = useState({
    teamCode: '',
    projectName: '',
    description: '',
    inviteCode: '',
    created_at: '',
    member_count: 0
  });

  // 원본 팀 데이터 (취소 시 복원용)
  const [originalTeamData, setOriginalTeamData] = useState({
    teamCode: '',
    projectName: '',
    description: '',
  });

  // 팀원 목록
  const [members, setMembers] = useState<TeamMember[]>([]);

  // 저장 중 상태
  const [isSaving, setIsSaving] = useState(false);

  // 팀 정보 불러오기
  useEffect(() => {
    const fetchTeamData = async () => {
      if (!teamId) {
        setError('팀 ID가 없습니다.');
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        const team = await getTeamById(Number(teamId));
        
        const teamInfo = {
          teamCode: team.teamCode,
          projectName: team.projectName,
          description: team.description || '',
          inviteCode: team.inviteCode,
          created_at: team.created_at,
          member_count: team.member_count
        };
        
        setTeamData(teamInfo);
        
        // 원본 데이터 저장 (취소 시 복원용)
        setOriginalTeamData({
          teamCode: team.teamCode,
          projectName: team.projectName,
          description: team.description || '',
        });
        
        // 팀원 목록 설정
        if (team.members) {
          setMembers(team.members);
        }
        
        setError(null);
      } catch (err) {
        console.error('팀 정보를 불러오는데 실패했습니다:', err);
        setError('팀 정보를 불러오는데 실패했습니다.');
      } finally {
        setLoading(false);
      }
    };

    fetchTeamData();
  }, [teamId]);

  // 외부 서비스 토큰 조회
  useEffect(() => {
    const fetchTokens = async () => {
      if (!teamId) return;

      try {
        const sources: TokenSource[] = ['notion', 'github', 'jira', 'mattermost', 'discord'];
        const tokenPromises = sources.map(source => 
          getTeamToken(Number(teamId), source).catch(() => ({ 
            has_token: false, 
            api_token: null,
            project_name: null,
            channel_id: null,
            webhook_url: null
          }))
        );
        
        const tokens = await Promise.all(tokenPromises);
        
        const newIntegrations: any = {};
        sources.forEach((source, index) => {
          newIntegrations[source] = {
            connected: tokens[index].has_token,
            data: tokens[index]
          };
        });
        
        setIntegrations(newIntegrations);
      } catch (err) {
        console.error('토큰 조회 실패:', err);
      }
    };

    fetchTokens();
  }, [teamId]);

  // 초대 URL 복사 핸들러
  const handleCopyInviteUrl = () => {
    navigator.clipboard.writeText(teamData.inviteCode);
    alert('초대 URL이 복사되었습니다!');
  };

  // 초대 URL 재발급 핸들러
  const handleRegenerateInviteUrl = async () => {
    if (!teamId) return;

    const confirmed = window.confirm(
      '초대 URL을 새로 발급하시겠습니까?\n기존 URL은 만료되며, 새 URL로만 팀에 가입할 수 있습니다.'
    );

    if (!confirmed) return;

    try {
      const newInviteUrl = await updateTeamInviteUrl(Number(teamId));
      setTeamData({
        ...teamData,
        inviteCode: newInviteUrl
      });
      alert('새로운 초대 URL이 발급되었습니다.');
    } catch (error) {
      console.error('초대 URL 재발급 실패:', error);
      alert('초대 URL 재발급에 실패했습니다. 다시 시도해주세요.');
    }
  };

  // 외부 서비스 통합 상태
  const [integrations, setIntegrations] = useState<Record<string, {
    connected: boolean;
    data?: any;
  }>>({
    notion: { connected: false },
    github: { connected: false },
    jira: { connected: false },
    mattermost: { connected: false },
    discord: { connected: false }
  });

  // 외부 서비스 토큰 입력 상태
  const [connectingService, setConnectingService] = useState<string | null>(null);
  const [tokenInputs, setTokenInputs] = useState<Record<string, Record<string, string>>>({});

  // 팀 정보 입력 핸들러
  const handleTeamInputChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setTeamData({
      ...teamData,
      [e.target.name]: e.target.value
    });
  };

  // 외부 서비스 연동 핸들러
  const handleIntegrationConnect = (service: string) => {
    setConnectingService(service);
  };

  // 토큰 입력 핸들러
  const handleTokenInputChange = (service: string, field: string, value: string) => {
    setTokenInputs({
      ...tokenInputs,
      [service]: {
        ...(tokenInputs[service] || {}),
        [field]: value
      }
    });
  };

  // 토큰 제출 핸들러
  const handleTokenSubmit = async (service: string) => {
    if (!teamId) return;
    
    const serviceInfo = getServiceInfo(service);
    const inputs = tokenInputs[service] || {};
    
    // 필수 필드 검증
    const missingFields = serviceInfo.fields
      .filter(field => field.required && !inputs[field.name]?.trim())
      .map(field => field.label);
    
    if (missingFields.length > 0) {
      alert(`다음 항목을 입력해주세요: ${missingFields.join(', ')}`);
      return;
    }

    try {
      // source에 따라 필요한 필드만 추출 (값이 있는 것만)
      const requestData: any = {};
      serviceInfo.fields.forEach(field => {
        const value = inputs[field.name]?.trim();
        if (value) {
          requestData[field.name] = value;
        }
      });

      await saveTeamToken(Number(teamId), service as TokenSource, requestData);
      
      setIntegrations({
        ...integrations,
        [service]: {
          connected: true,
          data: requestData
        }
      });
      
      // 입력 필드 초기화
      setTokenInputs({
        ...tokenInputs,
        [service]: {}
      });
      
      setConnectingService(null);
      alert('토큰이 저장되었습니다.');
    } catch (error) {
      console.error('토큰 저장 실패:', error);
      alert('토큰 저장에 실패했습니다. 다시 시도해주세요.');
    }
  };

  // 연결 취소 핸들러
  const handleCancelConnection = () => {
    if (connectingService) {
      setTokenInputs({
        ...tokenInputs,
        [connectingService]: {}
      });
    }
    setConnectingService(null);
  };

  // 연결 해제 핸들러 (모든 필드를 빈 문자열로 전송)
  const handleIntegrationDisconnect = async (service: string) => {
    if (!teamId) return;

    const serviceInfo = getServiceInfo(service);
    const confirmed = window.confirm(`${serviceInfo.name} 연동을 해제하시겠습니까?`);
    if (!confirmed) return;

    try {
      // 모든 필드를 빈 문자열로 설정하여 토큰 삭제
      const requestData: any = {};
      serviceInfo.fields.forEach(field => {
        requestData[field.name] = ' ';
      });

      await saveTeamToken(Number(teamId), service as TokenSource, requestData);
      
      setIntegrations({
        ...integrations,
        [service]: {
          connected: false
        }
      });
      
      alert('연동이 해제되었습니다.');
    } catch (error) {
      console.error('연동 해제 실패:', error);
      alert('연동 해제에 실패했습니다. 다시 시도해주세요.');
    }
  };

  // 팀 정보 저장 핸들러
  const handleSaveTeam = async () => {
    if (!teamId) return;

    try {
      setIsSaving(true);
      
      await updateTeam(Number(teamId), {
        teamCode: teamData.teamCode,
        projectName: teamData.projectName,
        description: teamData.description || undefined
      });

      alert('팀 정보가 수정되었습니다.');
      
      // 원본 데이터 업데이트
      setOriginalTeamData({
        teamCode: teamData.teamCode,
        projectName: teamData.projectName,
        description: teamData.description,
      });
    } catch (error) {
      console.error('팀 정보 수정 실패:', error);
      alert('팀 정보 수정에 실패했습니다. 다시 시도해주세요.');
    } finally {
      setIsSaving(false);
    }
  };

  // 팀 정보 취소 핸들러
  const handleCancelEdit = () => {
    setTeamData({
      ...teamData,
      teamCode: originalTeamData.teamCode,
      projectName: originalTeamData.projectName,
      description: originalTeamData.description,
    });
  };

  // 팀 탈퇴 핸들러
  const handleLeaveTeam = async () => {
    if (!teamId) return;

    const confirmed = window.confirm(
      `정말로 "${teamData.teamCode}" 팀에서 탈퇴하시겠습니까?\n탈퇴 후 다시 초대를 받아야 합니다.`
    );

    if (!confirmed) return;

    try {
      await leaveTeam(Number(teamId));
      alert('팀에서 탈퇴했습니다.');
      navigate('/teams');
    } catch (error) {
      console.error('팀 탈퇴 실패:', error);
      alert('팀 탈퇴에 실패했습니다. 다시 시도해주세요.');
    }
  };

  // 로딩 및 에러 처리
  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Header teamId={teamId} />
        <div className="max-w-6xl mx-auto p-6">
          <div className="flex items-center justify-center py-12">
            <i className="ri-loader-4-line animate-spin text-4xl text-primary"></i>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Header teamId={teamId} />
        <div className="max-w-6xl mx-auto p-6">
          <div className="flex flex-col items-center justify-center py-12">
            <i className="ri-error-warning-line text-4xl text-red-500 mb-2"></i>
            <p className="text-red-600">{error}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Header 
        teamId={teamId}
      />
      
      {/* 팀 설정 헤더 */}
      <div className="max-w-6xl mx-auto p-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">팀 설정</h1>
          <p className="text-gray-600 mt-1">팀 정보와 외부 서비스 연동을 관리하세요</p>
        </div>

        <div className="space-y-6">
          {/* 팀 정보 */}
          <Card>
            <h2 className="text-lg font-semibold text-gray-900 mb-6">팀 정보</h2>
            
            <form className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Input
                  label="팀 이름"
                  name="teamCode"
                  value={teamData.teamCode}
                  onChange={handleTeamInputChange}
                  icon="ri-team-line"
                />
                
                <Input
                  label="프로젝트 이름"
                  name="projectName"
                  value={teamData.projectName}
                  onChange={handleTeamInputChange}
                  icon="ri-folder-line"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">프로젝트 설명</label>
                <textarea
                  name="description"
                  value={teamData.description}
                  onChange={handleTeamInputChange}
                  rows={3}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
                  placeholder="프로젝트에 대한 간단한 설명을 입력하세요"
                />
              </div>

              {/* 팀 생성일 및 멤버 수 */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Input
                  label="생성일"
                  value={teamData.created_at ? formatDateKorean(teamData.created_at) : '-'}
                  disabled
                  icon="ri-calendar-line"
                />
                
                <Input
                  label="팀원 수"
                  value={`${teamData.member_count}명`}
                  disabled
                  icon="ri-team-line"
                />
              </div>
              
              <div className="flex justify-end space-x-4">
                <Button 
                  variant="outline" 
                  onClick={handleCancelEdit}
                  disabled={isSaving}
                >
                  취소
                </Button>
                <Button 
                  onClick={handleSaveTeam}
                  disabled={isSaving}
                >
                  {isSaving ? (
                    <>
                      <i className="ri-loader-4-line animate-spin mr-2"></i>
                      저장 중...
                    </>
                  ) : (
                    '저장'
                  )}
                </Button>
              </div>
            </form>
          </Card>

          {/* 팀원 목록 */}
          <Card>
            <h2 className="text-lg font-semibold text-gray-900 mb-6">팀원 관리</h2>
            
            {/* 초대 URL */}
            <div className="mb-6 p-4 bg-blue-50 rounded-lg border border-blue-200">
              <label className="block text-sm font-medium text-gray-700 mb-2">초대 URL</label>
              <div className="flex items-center space-x-3">
                <code className="flex-1 text-sm font-mono text-primary bg-white px-4 py-2 rounded-lg border border-blue-200 overflow-x-auto">
                  {teamData.inviteCode}
                </code>
                <Button 
                  size="md" 
                  onClick={handleCopyInviteUrl} 
                  className="flex-shrink-0"
                  disabled={!teamData.inviteCode}
                >
                  <i className="ri-file-copy-line mr-2"></i>
                  복사
                </Button>
                <Button 
                  size="md" 
                  variant="outline"
                  onClick={handleRegenerateInviteUrl} 
                  className="flex-shrink-0"
                  disabled={!teamData.inviteCode}
                >
                  <i className="ri-refresh-line mr-2"></i>
                  재발급
                </Button>
              </div>
              <p className="text-xs text-gray-600 mt-3">
                <i className="ri-information-line mr-1"></i>
                초대 URL은 24시간 후 만료됩니다. 만료된 경우 재발급 버튼을 눌러 새로운 URL을 생성하세요.
              </p>
            </div>

            {/* 팀원 목록 */}
            <div>
              <h3 className="text-base font-semibold text-gray-900 mb-4">
                팀원 목록
              </h3>
              
              {members.length > 0 ? (
                <div className="space-y-2">
                  {members.map((member) => (
                    <div 
                      key={member.id}
                      className="flex items-center justify-between p-4 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
                    >
                      <div className="flex items-center space-x-3">
                        <div className="w-10 h-10 bg-primary/10 rounded-full flex items-center justify-center">
                          <i className="ri-user-line text-primary text-lg"></i>
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{member.name}</p>
                          <p className="text-sm text-gray-600">{member.email}</p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <i className="ri-user-line text-4xl mb-2"></i>
                  <p className="text-sm">팀원 정보를 불러오는 중입니다...</p>
                </div>
              )}
            </div>
          </Card>

          {/* 외부 서비스 연동 */}
          <Card>
            <h2 className="text-lg font-semibold text-gray-900 mb-6">외부 서비스 연동</h2>
            
            <div className="space-y-6">
              {Object.entries(integrations).map(([service, config]) => {
                const serviceInfo = getServiceInfo(service);
                return (
                  <div key={service}>
                    <div className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                      <div className="flex items-center space-x-4">
                        <div className={`w-12 h-12 ${serviceInfo.bgColor} rounded-lg flex items-center justify-center`}>
                          <i className={`${serviceInfo.icon} text-white text-xl`}></i>
                        </div>
                        <div>
                          <h3 className="font-medium text-gray-900">{serviceInfo.name}</h3>
                          <p className="text-sm text-gray-600">{serviceInfo.description}</p>
                          {/* {config.connected && config.token && (
                            <p className="text-xs text-gray-500">토큰: {config.token}</p>
                          )} */}
                        </div>
                      </div>
                      <div className="flex items-center space-x-3">
                        {config.connected ? (
                          <>
                            <span className="px-2 py-1 text-xs bg-green-100 text-green-800 rounded-full">연결됨</span>
                            <Button variant="outline" size="sm" onClick={() => handleIntegrationDisconnect(service)}>
                              연결 해제
                            </Button>
                          </>
                        ) : (
                          <Button size="sm" onClick={() => handleIntegrationConnect(service)}>
                            연결하기
                          </Button>
                        )}
                      </div>
                    </div>
                    
                    {/* 토큰 입력 영역 */}
                    {connectingService === service && (
                      <div className="mt-4 p-4 bg-primary/10 rounded-lg">
                        <h4 className="text-sm font-medium text-primary mb-3">
                          {serviceInfo.name} 정보 입력
                        </h4>
                        <div className="space-y-3">
                          {serviceInfo.fields.map((field: any) => (
                            <div key={field.name}>
                              <label className="block text-xs font-medium text-gray-700 mb-1">
                                {field.label} {field.required && <span className="text-red-500">*</span>}
                              </label>
                              <Input
                                placeholder={field.placeholder}
                                value={tokenInputs[service]?.[field.name] || ''}
                                onChange={(e) => handleTokenInputChange(service, field.name, e.target.value)}
                                icon="ri-key-line"
                              />
                            </div>
                          ))}
                          <div className="flex justify-end space-x-2">
                            <Button variant="outline" size="sm" onClick={handleCancelConnection}>
                              취소
                            </Button>
                            <Button size="sm" onClick={() => handleTokenSubmit(service)}>
                              연결
                            </Button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            <div className="mt-6 p-4 bg-primary/10 rounded-lg">
              <div className="flex items-start space-x-3">
                <i className="ri-information-line text-primary mt-0.5"></i>
                <div>
                  <h4 className="text-sm font-medium text-primary">연동 안내</h4>
                  <p className="text-sm text-primary mt-1">
                    외부 서비스 연동을 통해 문서를 자동으로 동기화하고 프로젝트 관리를 효율적으로 할 수 있습니다.<br />
                    각 서비스의 API 토큰이 필요하며, 연결 후 자동으로 데이터가 동기화됩니다.
                  </p>
                </div>
              </div>
            </div>
          </Card>

          {/* 팀 탈퇴 영역 */}
          <Card>
            <h2 className="text-lg font-semibold text-gray-900 mb-6">팀 탈퇴하기</h2>
            
            <div className="p-4 rounded-lg bg-red-50">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <ul className="text-sm text-gray-600 space-y-1 m-2">
                    <li className="flex items-start">
                      <span className="text-red-500 mr-2">•</span>
                      <span className="text-red-700">팀에 대한 모든 접근 권한이 즉시 삭제됩니다</span>
                    </li>
                    <li className="flex items-start">
                      <span className="text-red-500 mr-2">•</span>
                      <span className="text-red-700">탈퇴 후 다시 초대를 받아야 합니다</span>
                    </li>
                    <li className="flex items-start">
                      <span className="text-red-500 mr-2">•</span>
                      <span className="text-red-700">이 작업은 되돌릴 수 없습니다</span>
                    </li>
                  </ul>
                </div>
                <Button 
                  variant="outline" 
                  size="md"
                  onClick={handleLeaveTeam}
                  className="flex-shrink-0 border-red-500 text-red-600 hover:bg-red-600 hover:text-white hover:border-red-600 transition-colors"
                >
                  <i className="ri-logout-box-line mr-2"></i>
                  탈퇴하기
                </Button>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
