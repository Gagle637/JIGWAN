import { faTrash } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { ConfirmButton } from '@/components/ui/ConfirmButton';
import { apiErrorMessage } from '@/features/report/apiErrorMessage';
import { useDeleteReportMutation } from '@/features/report/queries';
import { formatDateTime } from '@/lib/formatDateTime';
import type { ReportListItem, ReportStatus, ReportType } from '@/types/report';

interface ReportRowProps {
  item: ReportListItem;
  buildingId: number;
  onOpen: (reportId: number) => void;
}

const typeLabels: Record<ReportType, string> = { template: '기본', custom: '질문' };
const statusLabels: Record<ReportStatus, string> = { generating: '생성 중', ready: '완료', failed: '실패' };
const promptPreviewMaxLength = 30;

function promptPreview(prompt: string | null): string | null {
  if (prompt === null) return null;
  return prompt.length > promptPreviewMaxLength ? `${prompt.slice(0, promptPreviewMaxLength)}…` : prompt;
}

export function ReportRow({ item, buildingId, onOpen }: ReportRowProps) {
  const deleteMutation = useDeleteReportMutation(buildingId);

  const preview = promptPreview(item.user_prompt);

  return (
    <li>
      <div className="flex items-center gap-1 rounded-md hover:bg-surface-muted">
        <button
          type="button"
          className="flex min-w-0 flex-1 items-center justify-between gap-2 px-2 py-1.5 text-left text-sm text-foreground"
          onClick={() => onOpen(item.id)}
        >
          <span className="min-w-0 flex-1 truncate">
            <span className="text-foreground-muted">{typeLabels[item.report_type]}</span>
            {preview && <span className="ml-1">· {preview}</span>}
          </span>
          <span className="shrink-0 text-xs text-foreground-muted">{statusLabels[item.status]}</span>
          <span className="shrink-0 text-xs text-foreground-muted">{formatDateTime(item.created_at)}</span>
        </button>
        <ConfirmButton
          variant="ghost"
          size="sm"
          className="h-auto w-auto shrink-0 rounded p-1"
          ariaLabel="리포트 삭제"
          confirmLabel="정말 삭제"
          onConfirm={() => deleteMutation.mutate(item.id)}
        >
          <FontAwesomeIcon icon={faTrash} className="h-3 w-3" />
        </ConfirmButton>
      </div>
      {deleteMutation.isError && <p className="px-2 text-xs text-danger">{apiErrorMessage(deleteMutation.error)}</p>}
    </li>
  );
}
