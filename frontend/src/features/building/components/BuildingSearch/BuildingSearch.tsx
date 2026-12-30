import { useEffect, useId, useRef, useState } from 'react';
import type { ChangeEvent, CSSProperties, KeyboardEvent, RefObject } from 'react';

import { FloatPanel } from '@/components/ui/FloatPanel';
import { minSearchQueryLength, useBuildingSearchQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useMobileSearchHistory } from '@/features/building/useMobileSearchHistory';
import { cn } from '@/lib/cn';
import { useDebouncedValue } from '@/lib/useDebouncedValue';
import type { BuildingSearchResult, BuildingSearchResultBuilding } from '@/types/building';

import { GroupBuildingList } from './GroupBuildingList';
import { buildingSelectionLabel, resultTitle } from './resultText';
import { SearchResultList } from './SearchResultList';

const debounceMs = 300;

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
  const { select, buildingId } = useBuildingSelection();
  const containerRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();
  const [inputValue, setInputValue] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const [openGroup, setOpenGroup] = useState<BuildingSearchResult | null>(null);
  const returnScrollIndexRef = useRef<number | null>(null);
  const activeIndexFromKeyboardRef = useRef(false);
  // inputValue가 검색으로 고른 건물의 이름인지(true) 사용자가 직접 쓴 글자인지(false) 구분한다 —
  // 선택이 바뀌었을 때 전자만 지운다.
  const selectedResultIdRef = useRef<number | null>(null);
  const isSelectedTextRef = useRef(false);

  const debouncedQuery = useDebouncedValue(searchTerm.trim(), debounceMs);
  const queryEligible = debouncedQuery.length >= minSearchQueryLength;
  const { data, isFetching, isError, error } = useBuildingSearchQuery(debouncedQuery);
  const results = queryEligible ? (data?.results ?? []) : [];
  const isListVisible = isOpen && queryEligible;
  const activeOptionId = activeIndex === null
    ? undefined
    : openGroup
      ? `${listboxId}-building-${activeIndex}`
      : `${listboxId}-option-${activeIndex}`;

  useMobileSearchHistory({ isOpen, setIsOpen, queryEligible });

  useEffect(() => {
    setActiveIndex(null);
  }, [debouncedQuery]);

  useEffect(() => {
    if (!isOpen) {
      returnScrollIndexRef.current = null;
      setOpenGroup(null);
    }
  }, [isOpen]);

  useEffect(() => {
    if (openGroup) panelRef.current?.scrollTo({ top: 0 });
  }, [openGroup]);

  useEffect(() => {
    if (!isSelectedTextRef.current) return;
    if (buildingId === selectedResultIdRef.current) return;
    isSelectedTextRef.current = false;
    setInputValue('');
  }, [buildingId]);

  useEffect(() => {
    if (openGroup !== null) return;
    const index = returnScrollIndexRef.current;
    if (index === null) return;
    returnScrollIndexRef.current = null;
    document.getElementById(`${listboxId}-option-${index}`)?.scrollIntoView({ block: 'nearest' });
  }, [openGroup, listboxId]);

  useEffect(() => {
    if (!activeIndexFromKeyboardRef.current) return;
    activeIndexFromKeyboardRef.current = false;
    if (activeOptionId) document.getElementById(activeOptionId)?.scrollIntoView({ block: 'nearest' });
  }, [activeOptionId]);

  useEffect(() => {
    if (!isOpen) return;

    function handlePointerDown(event: MouseEvent) {
      // 묶음을 열고 닫는 클릭은 그 행을 바로 지우므로 event.target 대신 composedPath로 안쪽 클릭인지 본다.
      if (containerRef.current && event.composedPath().includes(containerRef.current)) return;
      setIsOpen(false);
    }

    document.addEventListener('mousedown', handlePointerDown);
    return () => document.removeEventListener('mousedown', handlePointerDown);
  }, [isOpen]);

  function openGroupRow(result: BuildingSearchResult, index: number) {
    returnScrollIndexRef.current = index;
    setActiveIndex(null);
    setOpenGroup(result);
  }

  function handleBack() {
    setActiveIndex(null);
    setOpenGroup(null);
  }

  function handleSelect(result: BuildingSearchResult) {
    select(result.id);
    selectedResultIdRef.current = result.id;
    isSelectedTextRef.current = true;
    setInputValue(resultTitle(result));
    setSearchTerm('');
    setIsOpen(false);
    setActiveIndex(null);
  }

  function handleRowAction(result: BuildingSearchResult, index: number) {
    if (result.building_count > 1) openGroupRow(result, index);
    else handleSelect(result);
  }

  function handleSelectBuilding(building: BuildingSearchResultBuilding) {
    if (!openGroup) return;
    select(building.id);
    selectedResultIdRef.current = building.id;
    isSelectedTextRef.current = true;
    setInputValue(buildingSelectionLabel(openGroup, building));
    setSearchTerm('');
    setIsOpen(false);
    setOpenGroup(null);
    setActiveIndex(null);
  }

  function handleHoverIndex(index: number) {
    activeIndexFromKeyboardRef.current = false;
    setActiveIndex(index);
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const value = event.target.value;
    isSelectedTextRef.current = false;
    setInputValue(value);
    setSearchTerm(value);
    setIsOpen(true);
    returnScrollIndexRef.current = null;
    setOpenGroup(null);
  }

  function handleClear() {
    isSelectedTextRef.current = false;
    setInputValue('');
    setSearchTerm('');
    setIsOpen(false);
    setActiveIndex(null);
    returnScrollIndexRef.current = null;
    setOpenGroup(null);
  }

  function handleResultsKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        return;
      }
      activeIndexFromKeyboardRef.current = true;
      setActiveIndex((prev) => {
        if (results.length === 0) return null;
        return prev === null ? 0 : Math.min(prev + 1, results.length - 1);
      });
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (!isOpen) return;
      activeIndexFromKeyboardRef.current = true;
      setActiveIndex((prev) => {
        if (results.length === 0) return null;
        return prev === null ? results.length - 1 : Math.max(prev - 1, 0);
      });
    } else if (event.key === 'Enter') {
      if (!isOpen || results.length === 0) return;
      const candidate = activeIndex !== null ? results[activeIndex] : results[0];
      if (candidate) {
        event.preventDefault();
        handleRowAction(candidate, activeIndex ?? 0);
      }
    } else if (event.key === 'Escape') {
      setIsOpen(false);
    }
  }

  function handleGroupKeyDown(event: KeyboardEvent<HTMLInputElement>, group: BuildingSearchResult) {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      activeIndexFromKeyboardRef.current = true;
      setActiveIndex((prev) => {
        if (group.buildings.length === 0) return null;
        return prev === null ? 0 : Math.min(prev + 1, group.buildings.length - 1);
      });
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      activeIndexFromKeyboardRef.current = true;
      setActiveIndex((prev) => {
        if (group.buildings.length === 0) return null;
        return prev === null ? group.buildings.length - 1 : Math.max(prev - 1, 0);
      });
    } else if (event.key === 'Enter') {
      if (activeIndex === null) return;
      const building = group.buildings[activeIndex];
      if (building) {
        event.preventDefault();
        handleSelectBuilding(building);
      }
    } else if (event.key === 'Escape') {
      handleBack();
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing) return;
    if (openGroup) handleGroupKeyDown(event, openGroup);
    else handleResultsKeyDown(event);
  }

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
          ref={panelRef}
          className={cn(resultsClassName ?? 'mt-1 w-full max-h-72 overflow-y-auto p-1', openGroup && 'p-0')}
          style={resultsStyle}
        >
          {openGroup
            ? (
                <GroupBuildingList
                  group={openGroup}
                  activeIndex={activeIndex}
                  listboxId={listboxId}
                  onHoverIndex={handleHoverIndex}
                  onBack={handleBack}
                  onSelectBuilding={handleSelectBuilding}
                />
              )
            : (
                <SearchResultList
                  isFetching={isFetching}
                  isError={isError}
                  error={error}
                  results={results}
                  activeIndex={activeIndex}
                  listboxId={listboxId}
                  onHoverIndex={handleHoverIndex}
                  onRowAction={handleRowAction}
                />
              )}
        </FloatPanel>
      )}
    </div>
  );
}
