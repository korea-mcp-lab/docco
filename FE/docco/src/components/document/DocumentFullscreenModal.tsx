import MarkdownRenderer from './MarkdownRenderer';

interface DocumentFullscreenModalProps {
  isOpen: boolean;
  onClose: () => void;
  document: {
    title: string;
    author: string;
    updatedAt: string;
    content: string;
  };
}

export default function DocumentFullscreenModal({
  isOpen,
  onClose,
  document
}: DocumentFullscreenModalProps) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-white overflow-hidden">
      {/* 모달 헤더 */}
      <div className="sticky top-0 bg-white border-b border-gray-200 shadow-sm z-10">
        <div className="max-w-5xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">{document.title}</h2>
              <div className="flex items-center space-x-4 text-xs text-gray-500 mt-1">
                <span className="flex items-center">
                  <i className="ri-user-line mr-1"></i>
                  {document.author}
                </span>
                <span className="flex items-center">
                  <i className="ri-calendar-line mr-1"></i>
                  {document.updatedAt}
                </span>
              </div>
            </div>
            <button
              onClick={onClose}
              className="flex items-center text-gray-600 hover:text-gray-900"
            >
              <i className="ri-close-line text-2xl"></i>
            </button>
          </div>
        </div>
      </div>

      {/* 모달 컨텐츠 */}
      <div className="h-full overflow-y-auto">
        <div className="max-w-5xl mx-auto px-6 pb-24">
          <MarkdownRenderer content={document.content} />
        </div>
      </div>
    </div>
  );
}
