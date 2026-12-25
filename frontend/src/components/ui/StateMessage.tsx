import { faExclamation } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { cn } from '@/lib/cn';

import { Button } from './Button';

interface StateMessageProps {
  variant: 'busy' | 'error';
  title: string;
  description?: string;
  compact?: boolean;
  elapsedLabel?: string;
  onRetry?: () => void;
  onBack?: () => void;
  backLabel?: string;
}

export function StateMessage({
  variant,
  title,
  description,
  compact = false,
  elapsedLabel,
  onRetry,
  onBack,
  backLabel,
}: StateMessageProps) {
  return (
    <div
      className="flex flex-1 flex-col items-center justify-center py-8 text-center"
      role={variant === 'busy' ? 'status' : 'alert'}
    >
      <div
        className={cn(
          'mb-5 grid size-state-icon flex-none place-content-center rounded-full',
          variant === 'busy' ? 'bg-surface-muted text-primary' : 'bg-danger-soft text-danger',
        )}
      >
        {variant === 'busy'
          ? (
              <span
                className="size-6 animate-spin rounded-full border-[2.5px] border-current border-r-transparent motion-reduce:animate-none"
                aria-hidden="true"
              />
            )
          : <FontAwesomeIcon icon={faExclamation} className="h-[28px] w-[28px]" aria-hidden="true" />}
      </div>
      <h2
        className={cn(
          'font-serif text-foreground',
          compact ? 'text-[22px] leading-[30px]' : 'text-title-lg',
        )}
      >
        {title}
      </h2>
      {description && (
        <p className="mt-2 max-w-state-desc text-balance text-body text-foreground-muted">
          {description}
        </p>
      )}
      {variant === 'busy' && elapsedLabel && (
        <p className="mt-4 text-label tabular-nums text-foreground-muted" aria-live="off">
          {elapsedLabel}
        </p>
      )}
      {(onRetry || onBack) && (
        <div className="mt-6 flex flex-col items-center gap-2">
          {onRetry && (
            <Button variant="primary" onClick={onRetry} className="min-w-[240px]">
              다시 시도
            </Button>
          )}
          {onBack && (
            <Button
              variant="text"
              onClick={onBack}
              className="h-10 text-foreground underline underline-offset-[3px]"
            >
              {backLabel}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
