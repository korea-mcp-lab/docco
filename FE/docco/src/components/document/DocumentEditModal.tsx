import { useState, useEffect } from 'react';
import Button from '../common/Button';
import MarkdownRenderer from './MarkdownRenderer';
import type { Document } from '../../api/docs';

interface DocumentEditModalProps {
  isOpen: boolean;
  onClose: () => void;
  document: Document;
  onSave: (data: { title: string; category: string; content: string }) => Promise<void>;
}

export default function DocumentEditModal({ isOpen, onClose, document, onSave }: DocumentEditModalProps) {
  const [title, setTitle] = useState(document.title);
  const [category, setCategory] = useState(document.category);
  const [content, setContent] = useState(document.content);
  const [isSaving, setIsSaving] = useState(false);
  const [contentTab, setContentTab] = useState<'edit' | 'preview'>('edit');

  // document가 변경되면 폼 초기화
  useEffect(() => {
    setTitle(document.title);
    setCategory(document.category);
    setContent(document.content);
    setContentTab('edit'); // 편집 탭으로 초기화
  }, [document]);

  const handleSave = async () => {
    try {
      setIsSaving(true);
      await onSave({ title, category, content });
      onClose();
    } catch (error) {
      console.error('저장 실패:', error);
      alert('문서 저장에 실패했습니다.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancel = () => {
    // 원래 값으로 되돌리기
    setTitle(document.title);
    setCategory(document.category);
    setContent(document.content);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] flex flex-col">
        {/* 헤더 */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <h2 className="text-xl font-bold text-gray-900">문서 편집</h2>
          <button
            onClick={handleCancel}
            className="text-gray-400 hover:text-gray-600 transition-colors"
          >
            <i className="ri-close-line text-2xl"></i>
          </button>
        </div>

        {/* 본문 */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {/* 제목 */}
          <div>
            <label className="block text-md font-medium text-gray-700 mb-2">
              제목
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary focus:border-transparent"
              placeholder="문서 제목을 입력하세요"
            />
          </div>

          {/* 카테고리 */}
          <div>
            <label className="block text-md font-medium text-gray-700 mb-2">
              카테고리
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary focus:border-transparent"
            >
              <option value="meeting">회의록</option>
              <option value="retrospective">회고록</option>
              <option value="technical">기술문서</option>
              <option value="spec">스펙 문서</option>
            </select>
          </div>

          {/* 내용 */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="block text-md font-medium text-gray-700">
                내용
              </label>
              <div className="flex items-center space-x-1 bg-gray-100 rounded-lg p-1">
                <button
                  onClick={() => setContentTab('edit')}
                  className={`px-3 py-1 text-sm font-medium rounded transition-colors ${
                    contentTab === 'edit'
                      ? 'bg-white text-primary shadow-sm'
                      : 'text-gray-600 hover:text-gray-900'
                  }`}
                >
                  <i className="ri-edit-line mr-1"></i>
                  편집
                </button>
                <button
                  onClick={() => setContentTab('preview')}
                  className={`px-3 py-1 text-sm font-medium rounded transition-colors ${
                    contentTab === 'preview'
                      ? 'bg-white text-primary shadow-sm'
                      : 'text-gray-600 hover:text-gray-900'
                  }`}
                >
                  <i className="ri-eye-line mr-1"></i>
                  미리보기
                </button>
              </div>
            </div>

            {contentTab === 'edit' ? (
              <textarea
                value={content}
                onChange={(e) => setContent(e.target.value)}
                rows={15}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary focus:border-transparent resize-none font-mono text-sm"
                placeholder="문서 내용을 입력하세요 (Markdown 형식 지원)"
              />
            ) : (
              <div className="w-full min-h-[400px] px-4 py-2 border border-gray-300 rounded-lg bg-gray-50 overflow-y-auto">
                {content ? (
                  <MarkdownRenderer content={content} />
                ) : (
                  <div className="flex items-center justify-center h-full text-gray-400">
                    <div className="text-center">
                      <i className="ri-file-text-line text-4xl mb-2"></i>
                      <p className="text-sm">미리볼 내용이 없습니다</p>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* 푸터 */}
        <div className="flex items-center justify-end space-x-3 p-6 border-t border-gray-200">
          <Button variant="ghost" onClick={handleCancel} disabled={isSaving}>
            취소
          </Button>
          <Button onClick={handleSave} disabled={isSaving}>
            {isSaving ? (
              <>
                <i className="ri-loader-4-line animate-spin mr-2"></i>
                저장 중...
              </>
            ) : (
              <>
                저장
              </>
            )}
          </Button>
        </div>
      </div>
    </div>
  );
}
