import { faCircleExclamation } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { Button } from './Button';

interface StateMessageProps {
  title: string;
  description?: string;
  onRetry?: () => void;
  onBack?: () => void;
  backLabel?: string;
}

export function StateMessage({ title, description, onRetry, onBack, backLabel }: StateMessageProps) {
  return (
    <div className="flex flex-col items-start gap-2.5" role="alert">
      <FontAwesomeIcon icon={faCircleExclamation} className="h-[18px] w-[18px] text-danger" aria-hidden="true" />
      <h2 className="font-serif text-title-lg text-foreground">{title}</h2>
      {description && <p className="max-w-[340px] text-body text-foreground-muted">{description}</p>}
      {(onRetry || onBack) && (
        <div className="mt-1 flex items-center gap-5">
          {onRetry && (
            <Button variant="secondary" size="sm" onClick={onRetry}>
              다시 시도
            </Button>
          )}
          {onBack && (
            <Button variant="text" onClick={onBack}>
              {backLabel}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
