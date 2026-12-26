import type { RefObject } from 'react';
import { faArrowLeft, faLocationDot, faMinus, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { PanelIconButton } from '@/components/ui/PanelIconButton';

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
    <div className="flex h-panel-bar flex-none items-center gap-4 border-b border-border bg-surface py-0 pr-1 pl-8">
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
        <div className="flex flex-none items-center gap-0.5">
          {onLocate && (
            <PanelIconButton
              size="sm"
              aria-label="건물 위치로 이동"
              title="건물 위치로 이동"
              disabled={locateDisabled}
              onClick={onLocate}
            >
              <FontAwesomeIcon icon={faLocationDot} className="h-3.5 w-3.5" aria-hidden="true" />
            </PanelIconButton>
          )}
          {onMinimize && (
            <PanelIconButton
              size="sm"
              ref={minimizeButtonRef}
              aria-label="패널 최소화"
              aria-expanded={true}
              onClick={onMinimize}
            >
              <FontAwesomeIcon icon={faMinus} className="h-3.5 w-3.5" aria-hidden="true" />
            </PanelIconButton>
          )}
          <PanelIconButton size="sm" aria-label="닫기" onClick={onClose}>
            <FontAwesomeIcon icon={faXmark} className="h-3.5 w-3.5" aria-hidden="true" />
          </PanelIconButton>
        </div>
      </div>
    </div>
  );
}
