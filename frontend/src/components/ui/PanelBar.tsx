import type { RefObject } from 'react';
import { faArrowLeft, faLocationDot, faMinus, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

const locateButtonClassName
  = 'grid h-9 w-9 place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground disabled:text-foreground-disabled disabled:hover:bg-transparent disabled:hover:text-foreground-disabled';

interface PanelBarProps {
  title?: string;
  onBack?: () => void;
  backLabel?: string;
  onDelete?: () => void;
  deleteLabel?: string;
  onLocate?: () => void;
  locateDisabled?: boolean;
  onMinimize?: () => void;
  minimizeButtonRef?: RefObject<HTMLButtonElement | null>;
  onClose: () => void;
}

export function PanelBar({
  title,
  onBack,
  backLabel,
  onDelete,
  deleteLabel,
  onLocate,
  locateDisabled,
  onMinimize,
  minimizeButtonRef,
  onClose,
}: PanelBarProps) {
  return (
    <div className="flex h-panel-bar flex-none items-center gap-4 border-b border-border bg-surface py-0 pr-3 pl-8">
      {title && <span className="text-label font-medium text-foreground-muted">{title}</span>}
      {onBack && (
        <button
          type="button"
          className="flex items-center gap-1.5 text-label font-medium text-foreground hover:underline"
          onClick={onBack}
        >
          <FontAwesomeIcon icon={faArrowLeft} className="h-3.5 w-3.5" aria-hidden="true" />
          {backLabel}
        </button>
      )}
      <div className="ml-auto flex items-center gap-2">
        {onDelete && (
          <button
            type="button"
            className="text-label font-medium text-foreground-muted hover:underline"
            onClick={onDelete}
          >
            {deleteLabel}
          </button>
        )}
        {onLocate && (
          <button
            type="button"
            aria-label="건물 위치로 이동"
            title="건물 위치로 이동"
            disabled={locateDisabled}
            className={locateButtonClassName}
            onClick={onLocate}
          >
            <FontAwesomeIcon icon={faLocationDot} className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
        {onMinimize && (
          <button
            type="button"
            ref={minimizeButtonRef}
            aria-label="패널 최소화"
            aria-expanded={true}
            className="grid h-9 w-9 place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground"
            onClick={onMinimize}
          >
            <FontAwesomeIcon icon={faMinus} className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
        <button
          type="button"
          aria-label="닫기"
          className="grid h-9 w-9 place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground"
          onClick={onClose}
        >
          <FontAwesomeIcon icon={faXmark} className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
