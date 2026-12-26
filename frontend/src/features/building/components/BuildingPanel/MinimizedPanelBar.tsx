import type { RefObject } from 'react';
import { faChevronDown, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

interface MinimizedPanelBarProps {
  hidden: boolean;
  name: string | null;
  address: string | null;
  onExpand: () => void;
  onClose: () => void;
  expandButtonRef: RefObject<HTMLButtonElement | null>;
}

const administrativeSuffixes = ['시', '도', '군', '구'];

function shortenAddress(address: string): string {
  const tokens = address.trim().split(/\s+/);
  let start = 0;
  while (start < tokens.length - 1 && administrativeSuffixes.some((suffix) => tokens[start].endsWith(suffix))) {
    start += 1;
  }
  return tokens.slice(start).join(' ');
}

export function MinimizedPanelBar({
  hidden,
  name,
  address,
  onExpand,
  onClose,
  expandButtonRef,
}: MinimizedPanelBarProps) {
  const displayName = name ?? (address ? shortenAddress(address) : '선택한 건물');
  const displayTitle = name ? undefined : (address ?? undefined);

  return (
    <div hidden={hidden} className="flex h-panel-bar flex-none items-center gap-2 bg-surface py-0 pr-3 pl-4">
      <button
        type="button"
        title={displayTitle}
        className="min-w-0 flex-1 truncate text-left text-label font-medium text-foreground hover:underline"
        onClick={onExpand}
      >
        {displayName}
      </button>
      <button
        type="button"
        ref={expandButtonRef}
        aria-label="패널 펼치기"
        aria-expanded={false}
        className="grid h-9 w-9 flex-none place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground"
        onClick={onExpand}
      >
        <FontAwesomeIcon icon={faChevronDown} className="h-4 w-4" aria-hidden="true" />
      </button>
      <button
        type="button"
        aria-label="닫기"
        className="grid h-9 w-9 flex-none place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground"
        onClick={onClose}
      >
        <FontAwesomeIcon icon={faXmark} className="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  );
}
