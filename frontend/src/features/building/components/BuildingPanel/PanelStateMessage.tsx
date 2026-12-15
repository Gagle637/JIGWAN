import { Button } from '@/components/ui/Button';

interface PanelStateMessageProps {
  description?: string;
  onRetry?: () => void;
}

export function PanelStateMessage({ description, onRetry }: PanelStateMessageProps) {
  return (
    <div className="flex flex-col items-start gap-2.5" role="alert">
      <h2 className="font-serif text-title-lg text-foreground">정보를 불러오지 못했어요</h2>
      <p className="max-w-[340px] text-body text-foreground-muted">
        {description ?? '네트워크 상태를 확인하고 다시 시도해 주세요.'}
      </p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          다시 시도
        </Button>
      )}
    </div>
  );
}
