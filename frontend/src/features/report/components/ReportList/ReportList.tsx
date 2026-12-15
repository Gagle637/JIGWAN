import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { InfoSection } from '@/components/ui/InfoSection';
import { Textarea } from '@/components/ui/Textarea';
import { apiErrorMessage } from '@/features/report/apiErrorMessage';
import { useCreateReportMutation, useReportListQuery } from '@/features/report/queries';
import { buildLoginPath } from '@/lib/loginRedirect';
import type { Radius } from '@/types/insight';

import { ReportRow } from './ReportRow';

interface ReportListProps {
  buildingId: number;
  radius: Radius;
  onOpenReport: (reportId: number) => void;
}

const promptMaxLength = 500;

export function ReportList({ buildingId, radius, onOpenReport }: ReportListProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();
  const { data: list } = useReportListQuery(buildingId, isAuthenticated);
  const createMutation = useCreateReportMutation(buildingId);
  const [prompt, setPrompt] = useState('');

  if (!isAuthenticated) {
    return (
      <InfoSection title="리포트">
        <p className="text-body-sm text-foreground-muted">리포트를 만들려면 로그인이 필요해요.</p>
        <Link to={buildLoginPath(location)} className="mt-2 inline-block text-body-sm text-primary underline">
          로그인
        </Link>
      </InfoSection>
    );
  }

  const hasGenerating = list?.some((item) => item.status === 'generating') ?? false;
  const isCreating = createMutation.isPending;
  const isLocked = isCreating || hasGenerating;
  const cardTitle = list && list.length > 0 ? `리포트 ${list.length}` : '리포트';

  function handleCreateTemplate() {
    createMutation.mutate(
      { radius_m: radius, report_type: 'template' },
      { onSuccess: (data) => onOpenReport(data.report_id) },
    );
  }

  function handleCreateCustom() {
    const trimmed = prompt.trim();
    if (!trimmed) return;
    createMutation.mutate(
      { radius_m: radius, report_type: 'custom', prompt: trimmed },
      {
        onSuccess: (data) => {
          setPrompt('');
          onOpenReport(data.report_id);
        },
      },
    );
  }

  return (
    <InfoSection title={cardTitle}>
      {hasGenerating && (
        <p className="mb-2 text-caption text-foreground-muted">생성 중인 리포트가 끝나면 새로 만들 수 있어요.</p>
      )}
      {createMutation.isError && <p className="mb-2 text-caption text-danger">{apiErrorMessage(createMutation.error)}</p>}

      <Button className="w-full" size="sm" disabled={isLocked} onClick={handleCreateTemplate}>
        기본 리포트 만들기
      </Button>

      <div className="mt-2">
        <Textarea
          className="w-full"
          rows={3}
          placeholder="건물에 대해 궁금한 점을 물어보세요"
          value={prompt}
          maxLength={promptMaxLength}
          disabled={isLocked}
          onChange={(event) => setPrompt(event.target.value)}
        />
        <p className="mt-0.5 text-right text-caption text-foreground-muted">
          {prompt.length}/{promptMaxLength}
        </p>
        <Button
          variant="ghost"
          size="sm"
          className="mt-1 w-full"
          disabled={isLocked || prompt.trim() === ''}
          onClick={handleCreateCustom}
        >
          질문하기
        </Button>
      </div>

      {list && list.length > 0 && (
        <ul className="mt-3 space-y-0.5 border-t border-border pt-2">
          {list.map((item) => (
            <ReportRow key={item.id} item={item} buildingId={buildingId} onOpen={onOpenReport} />
          ))}
        </ul>
      )}
    </InfoSection>
  );
}
