import { useState } from 'react';
import Button from '../common/Button';

interface TeamCreatedModalProps {
  isOpen: boolean;
  inviteUrl: string;
  onClose: () => void;
  onGoToDashboard: () => void;
}

export default function TeamCreatedModal({ 
  isOpen, 
  inviteUrl, 
  onClose, 
  onGoToDashboard 
}: TeamCreatedModalProps) {
  const [copied, setCopied] = useState(false);

  if (!isOpen) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(inviteUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('복사 실패:', err);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md mx-4 p-8">
        {/* 성공 아이콘 */}
        <div className="flex justify-center mb-6">
          <div className="w-20 h-20 rounded-full bg-green-100 flex items-center justify-center">
            <i className="ri-check-line text-4xl text-green-600"></i>
          </div>
        </div>

        {/* 메시지 */}
        <div className="text-center mb-6">
          <h2 className="text-2xl font-bold text-gray-900 mb-2">
            팀이 생성되었습니다!
          </h2>
          <p className="text-gray-600">
            팀원들을 초대해보세요
          </p>
        </div>

        {/* 초대 URL */}
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 text-center mb-3">
            팀원 초대 URL
          </label>
          <div className="flex items-center gap-2">
            <div className="flex-1 px-4 py-3 bg-gray-50 border border-gray-200 rounded-lg overflow-x-auto scrollbar-hide">
              <span className="text-sm font-mono text-gray-900 whitespace-nowrap">
                {inviteUrl || '초대 URL 생성 중...'}
              </span>
            </div>
            <button
              onClick={handleCopy}
              className="px-4 py-3 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors flex-shrink-0"
              title="복사"
              disabled={!inviteUrl}
            >
              <i className={`${copied ? 'ri-check-line text-green-600' : 'ri-file-copy-line text-gray-600'} text-xl`}></i>
            </button>
          </div>
        </div>

        {/* 안내 메시지 */}
        <div className="bg-primary/10 border border-primary-200 rounded-lg p-4 mb-6">
          <div className="flex items-center gap-3">
            <i className="ri-information-line text-primary text-xl flex-shrink-0"></i>
            <p className="text-sm text-primary">
              복사 버튼을 눌러 팀원들에게 초대 URL을 공유하세요
            </p>
          </div>
        </div>

        {/* 버튼 영역 */}
        <div className="flex gap-3">
          <Button
            variant="outline"
            className="flex-1"
            onClick={onClose}
          >
            나중에 초대
          </Button>
          <Button
            className="flex-1"
            onClick={onGoToDashboard}
          >
            대시보드로 이동
          </Button>
        </div>
      </div>
    </div>
  );
}
