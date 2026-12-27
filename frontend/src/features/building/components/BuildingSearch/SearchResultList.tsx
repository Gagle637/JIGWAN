import { faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { ApiError } from '@/api/fetch';
import { cn } from '@/lib/cn';
import type { BuildingSearchResult } from '@/types/building';

import { resultSubtitle, resultTitle } from './resultText';

interface SearchResultListProps {
  isFetching: boolean;
  isError: boolean;
  error: unknown;
  results: BuildingSearchResult[];
  activeIndex: number | null;
  listboxId: string;
  onHoverIndex: (index: number) => void;
  onRowAction: (result: BuildingSearchResult, index: number) => void;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.code === 'RATE_LIMITED') {
    return '검색 요청이 많아요. 잠시 후 다시 시도해 주세요.';
  }
  return '검색 중 오류가 발생했어요.';
}

export function SearchResultList({
  isFetching,
  isError,
  error,
  results,
  activeIndex,
  listboxId,
  onHoverIndex,
  onRowAction,
}: SearchResultListProps) {
  return (
    <ul id={listboxId} role="listbox">
      {isFetching && <li className="px-2 py-1.5 text-label text-foreground-muted">검색 중...</li>}
      {!isFetching && isError && (
        <li className="px-2 py-1.5 text-label text-foreground-muted">{errorMessage(error)}</li>
      )}
      {!isFetching && !isError && results.length === 0 && (
        <li className="px-2 py-1.5 text-label text-foreground-muted">검색 결과가 없어요.</li>
      )}
      {!isFetching
        && !isError
        && results.map((result, index) => (
          <li
            key={result.id}
            id={`${listboxId}-option-${index}`}
            role="option"
            aria-selected={index === activeIndex}
            className={cn(
              'flex min-h-11 cursor-pointer items-center justify-between gap-2 px-2 py-1.5',
              index === activeIndex && 'bg-surface-muted',
            )}
            onMouseDown={(event) => {
              event.preventDefault();
              onRowAction(result, index);
            }}
            onMouseEnter={() => onHoverIndex(index)}
          >
            <div className="min-w-0">
              <p className="truncate text-body text-foreground">{resultTitle(result)}</p>
              {resultSubtitle(result) && (
                <p className="truncate text-caption text-foreground-muted">{resultSubtitle(result)}</p>
              )}
            </div>
            {result.building_count > 1 && (
              <div className="flex flex-none items-center gap-1.5 text-label text-foreground-muted">
                <span>건물 {result.building_count}개</span>
                <FontAwesomeIcon icon={faChevronRight} className="h-2.5 w-2.5" aria-hidden="true" />
              </div>
            )}
          </li>
        ))}
    </ul>
  );
}
