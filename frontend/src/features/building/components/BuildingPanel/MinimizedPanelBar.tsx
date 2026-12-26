import type { RefObject } from 'react';
import { faChevronDown, faLocationDot, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

const iconButtonClassName
  = 'grid h-7 w-7 flex-none place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground disabled:text-foreground-disabled disabled:hover:bg-transparent disabled:hover:text-foreground-disabled';

interface MinimizedPanelBarProps {
  hidden: boolean;
  name: string | null;
  address: string | null;
  onExpand: () => void;
  onClose: () => void;
  onLocate: () => void;
  locateDisabled: boolean;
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
  onLocate,
  locateDisabled,
  expandButtonRef,
}: MinimizedPanelBarProps) {
  const displayName = name ?? (address ? shortenAddress(address) : '선택한 건물');
  const displayTitle = name ? undefined : (address ?? undefined);

  return (
    <div hidden={hidden} className="flex h-full flex-none items-center gap-2 bg-surface pr-1 pl-4">
      <button
        type="button"
        title={displayTitle}
        className="min-w-0 flex-1 truncate text-left text-label font-medium text-foreground hover:underline"
        onClick={onExpand}
      >
        {displayName}
      </button>
      <div className="flex flex-none items-center gap-0.5">
        <button
          type="button"
          aria-label="건물 위치로 이동"
          title="건물 위치로 이동"
          disabled={locateDisabled}
          className={iconButtonClassName}
          onClick={onLocate}
        >
          <FontAwesomeIcon icon={faLocationDot} className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
        <button
          type="button"
          ref={expandButtonRef}
          aria-label="패널 펼치기"
          aria-expanded={false}
          className={iconButtonClassName}
          onClick={onExpand}
        >
          <FontAwesomeIcon icon={faChevronDown} className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
        <button
          type="button"
          aria-label="닫기"
          className={iconButtonClassName}
          onClick={onClose}
        >
          <FontAwesomeIcon icon={faXmark} className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
