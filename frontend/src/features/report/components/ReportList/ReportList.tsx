import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { InfoSection } from '@/components/ui/InfoSection';
import { Textarea } from '@/components/ui/Textarea';
import { buildLoginPath } from '@/lib/loginRedirect';
import type { ReportListItem } from '@/types/report';

import { ReportRow } from './ReportRow';

interface ReportListProps {
  buildingId: number;
  list: ReportListItem[] | undefined;
  isLocked: boolean;
  hasGenerating: boolean;
  prompt: string;
  setPrompt: (value: string) => void;
  onCreateCustom: () => void;
  onOpenReport: (reportId: number) => void;
}

const promptMaxLength = 500;

export function ReportList({
  buildingId,
  list,
  isLocked,
  hasGenerating,
  prompt,
  setPrompt,
  onCreateCustom,
  onOpenReport,
}: ReportListProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();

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

  const cardTitle = list && list.length > 0 ? `리포트 · ${list.length}개` : '리포트';

  return (
    <InfoSection title={cardTitle}>
      {hasGenerating && (
        <p className="mb-2 text-caption text-foreground-muted">생성 중인 리포트가 끝나면 새로 만들 수 있어요.</p>
      )}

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
        onClick={onCreateCustom}
      >
        질문하기
      </Button>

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
