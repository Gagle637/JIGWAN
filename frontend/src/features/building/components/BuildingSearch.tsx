import { useEffect, useId, useRef, useState } from 'react';
import type { ChangeEvent, CSSProperties, KeyboardEvent, RefObject } from 'react';

import { ApiError } from '@/api/fetch';
import { FloatPanel } from '@/components/ui/FloatPanel';
import { minSearchQueryLength, useBuildingSearchQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useMobileSearchHistory } from '@/features/building/useMobileSearchHistory';
import { cn } from '@/lib/cn';
import { useDebouncedValue } from '@/lib/useDebouncedValue';
import type { BuildingSearchResult } from '@/types/building';

const debounceMs = 300;

function resultLabel(result: BuildingSearchResult): string {
  return result.name ?? result.address ?? '이름 없음';
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.code === 'RATE_LIMITED') {
    return '검색 요청이 많아요. 잠시 후 다시 시도해 주세요.';
  }
  return '검색 중 오류가 발생했어요.';
}

interface BuildingSearchProps {
  inputRef: RefObject<HTMLInputElement | null>;
  isCompact?: boolean;
  fullWidth?: boolean;
  // 있으면 결과 목록을 보통 흐름이 아니라 가장 가까운 position 조상 기준 absolute로 띄운다 —
  // 그 조상을 정하는 건 호출하는 쪽의 몫이라 여기서 레이아웃을 모른다.
  resultsClassName?: string;
  resultsStyle?: CSSProperties;
}

export function BuildingSearch({
  inputRef,
  isCompact = false,
  fullWidth = false,
  resultsClassName,
  resultsStyle,
}: BuildingSearchProps) {
  const { select } = useBuildingSelection();
  const containerRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();
  const [inputValue, setInputValue] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  const debouncedQuery = useDebouncedValue(searchTerm.trim(), debounceMs);
  const queryEligible = debouncedQuery.length >= minSearchQueryLength;
  const { data, isFetching, isError, error } = useBuildingSearchQuery(debouncedQuery);
  const results = queryEligible ? (data?.results ?? []) : [];
  const isListVisible = isOpen && queryEligible;

  useMobileSearchHistory({ isOpen, setIsOpen, queryEligible });

  useEffect(() => {
    setActiveIndex(null);
  }, [debouncedQuery]);

  useEffect(() => {
    if (!isOpen) return;

    function handlePointerDown(event: MouseEvent) {
      if (event.target instanceof Node && containerRef.current?.contains(event.target)) return;
      setIsOpen(false);
    }

    document.addEventListener('mousedown', handlePointerDown);
    return () => document.removeEventListener('mousedown', handlePointerDown);
  }, [isOpen]);

  function handleSelect(result: BuildingSearchResult) {
    select(result.id);
    setInputValue(resultLabel(result));
    setSearchTerm('');
    setIsOpen(false);
    setActiveIndex(null);
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const value = event.target.value;
    setInputValue(value);
    setSearchTerm(value);
    setIsOpen(true);
  }

  function handleClear() {
    setInputValue('');
    setSearchTerm('');
    setIsOpen(false);
    setActiveIndex(null);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing) return;

    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        return;
      }
      setActiveIndex((prev) => {
        if (results.length === 0) return null;
        return prev === null ? 0 : Math.min(prev + 1, results.length - 1);
      });
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (!isOpen) return;
      setActiveIndex((prev) => {
        if (results.length === 0) return null;
        return prev === null ? results.length - 1 : Math.max(prev - 1, 0);
      });
    } else if (event.key === 'Enter') {
      if (!isOpen || results.length === 0) return;
      const candidate = activeIndex !== null ? results[activeIndex] : results[0];
      if (candidate) {
        event.preventDefault();
        handleSelect(candidate);
      }
    } else if (event.key === 'Escape') {
      setIsOpen(false);
    }
  }

  const activeOptionId = activeIndex !== null ? `${listboxId}-option-${activeIndex}` : undefined;

  return (
    <div
      ref={containerRef}
      // MobileSideButtons의 바깥 클릭 닫기가 먼저 패널을 닫아버리는 레이스를 막는다 — 패널 전환은 useMobileSearchHistory가 책임진다.
      data-m-panel-self-close
      className={cn(
        'z-30',
        resultsClassName === undefined && 'relative',
        fullWidth ? 'w-full' : isCompact ? 'w-64' : 'w-80',
      )}
    >
      <div className="relative">
        <input
          ref={inputRef}
          role="combobox"
          aria-expanded={isListVisible}
          aria-controls={listboxId}
          aria-activedescendant={activeOptionId}
          aria-autocomplete="list"
          autoComplete="off"
          placeholder="건물명, 동명, 지번으로 검색"
          value={inputValue}
          onChange={handleChange}
          onFocus={() => setIsOpen(true)}
          onMouseDown={() => setIsOpen(true)}
          onKeyDown={handleKeyDown}
          className={cn(
            'w-full pr-8 text-foreground placeholder:text-foreground-muted focus:outline-none focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring',
            fullWidth
              ? 'h-full border-0 bg-transparent pl-1 text-[15px] leading-5'
              : 'h-map-control border border-border-strong bg-surface px-3 text-label',
          )}
        />
        {inputValue.length > 0 && (
          <button
            type="button"
            aria-label="검색어 지우기"
            className="absolute right-2 top-1/2 -translate-y-1/2 text-foreground-muted hover:text-foreground"
            onMouseDown={(event) => event.preventDefault()}
            onClick={handleClear}
          >
            ×
          </button>
        )}
      </div>
      {isListVisible && (
        <FloatPanel
          className={resultsClassName ?? 'mt-1 w-full max-h-72 overflow-y-auto p-2'}
          style={resultsStyle}
        >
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
                  className={cn('cursor-pointer px-2 py-1.5', index === activeIndex && 'bg-surface-muted')}
                  onMouseDown={(event) => {
                    event.preventDefault();
                    handleSelect(result);
                  }}
                  onMouseEnter={() => setActiveIndex(index)}
                >
                  <p className="text-body text-foreground">{resultLabel(result)}</p>
                  {result.name && result.address && (
                    <p className="text-caption text-foreground-muted">{result.address}</p>
                  )}
                </li>
              ))}
          </ul>
        </FloatPanel>
      )}
    </div>
  );
}
