import { useState } from 'react';
import Button from '../common/Button';

interface CreateTeamModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (teamData: TeamFormData) => void;
}

export interface TeamFormData {
  teamCode: string;
  projectName: string;
  description: string;
}

export default function CreateTeamModal({ isOpen, onClose, onSubmit }: CreateTeamModalProps) {
  const [formData, setFormData] = useState<TeamFormData>({
    teamCode: '',
    projectName: '',
    description: ''
  });

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit(formData);
    // 폼 초기화
    setFormData({
      teamCode: '',
      projectName: '',
      description: ''
    });
  };

  const handleCancel = () => {
    // 폼 초기화
    setFormData({
      teamCode: '',
      projectName: '',
      description: ''
    });
    onClose();
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg mx-4 relative">
        {/* 닫기 버튼 */}
        <button
          onClick={handleCancel}
          className="absolute top-5 right-5 text-gray-400 hover:text-gray-600 transition-colors"
        >
          <i className="ri-close-line text-2xl"></i>
        </button>

        {/* 모달 헤더 */}
        <div className="px-8 pt-8 pb-6">
          <h2 className="text-2xl font-bold text-gray-900">새 팀 만들기</h2>
        </div>

        {/* 모달 폼 */}
        <form onSubmit={handleSubmit} className="px-8 pb-8">
          <div className="space-y-5">
            {/* 팀 코드 (팀 이름) */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                팀 코드 <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                name="teamCode"
                value={formData.teamCode}
                onChange={handleChange}
                placeholder="예: SSAFY-A404"
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
                required
              />
              <p className="mt-1 text-sm text-gray-500">팀을 식별할 고유한 코드를 입력하세요</p>
            </div>

            {/* 프로젝트 이름 */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                프로젝트 이름 <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                name="projectName"
                value={formData.projectName}
                onChange={handleChange}
                placeholder="예: DocAgent 프로젝트"
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
                required
              />
            </div>

            {/* 프로젝트 설명 */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                프로젝트 설명
              </label>
              <textarea
                name="description"
                value={formData.description}
                onChange={handleChange}
                placeholder="프로젝트에 대한 간략한 설명을 입력하세요"
                rows={4}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all resize-none"
              />
            </div>
          </div>

          {/* 버튼 영역 */}
          <div className="flex gap-3 mt-6">
            <Button
              type="button"
              variant="secondary"
              className="flex-1"
              onClick={handleCancel}
            >
              취소
            </Button>
            <Button
              type="submit"
              className="flex-1"
            >
              팀 생성하기
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
