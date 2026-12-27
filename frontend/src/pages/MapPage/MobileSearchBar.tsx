import type { CSSProperties, RefObject } from 'react';
import { faUser } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import sealHeader from '@/assets/brand/jigwan-seal-128.png';
import { BuildingSearch } from '@/features/building/components/BuildingSearch/BuildingSearch';
import { buildLoginPath } from '@/lib/loginRedirect';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

interface MobileSearchBarProps {
  searchInputRef: RefObject<HTMLInputElement | null>;
}

const searchResultsClassName = 'absolute -inset-x-px top-full mt-1 w-auto overflow-y-auto p-2';
// 검색 바(m-inset + control-height) 아래로 내려온 만큼을 100dvh에서 빼고, 시트가 떠 있으면
// 그 위 가장자리(--m-sheet-offset)를, 없으면 최소 m-inset을 바닥 여백으로 남긴다 — 그 값과
// 50dvh 중 작은 쪽으로 제한해 결과가 많아도 화면을 거의 다 덮지 않게 한다.
const searchResultsStyle: CSSProperties = {
  maxHeight:
    'min(50dvh, calc(100dvh - var(--spacing-m-inset) - var(--spacing-control-height) - 4px - max(var(--m-sheet-offset, 0px), var(--spacing-m-inset))))',
};

export function MobileSearchBar({ searchInputRef }: MobileSearchBarProps) {
  const location = useLocation();
  const isAuthenticated = useIsAuthenticated();
  const openPanel = useFloatingPanelStore((state) => state.openPanel);
  const setOpenPanel = useFloatingPanelStore((state) => state.setOpenPanel);
  const isSearchOpen = readMobileLocationState(location.state).mobileSearchOpen === true;

  // 패널이 열린 채 다른 화면으로 이동하면 replace로 그 칸을 바로 치환한다 — navigate(-1)과
  // 이동이 겹치면(go(-1)이 비동기라) 순서가 꼬일 수 있어 닫기를 따로 안 부른다.
  function handleNavigateAway() {
    if (openPanel !== null) setOpenPanel(null);
  }

  return (
    <div className="relative flex h-control-height items-center border border-border-strong bg-surface">
      <Link
        to="/"
        aria-label="지관 처음 화면"
        replace={openPanel !== null || isSearchOpen}
        onClick={handleNavigateAway}
        data-m-panel-self-close
        className="ml-[7px] mr-1.5 flex-none"
      >
        <img src={sealHeader} alt="" className="size-seal-min" />
      </Link>
      <BuildingSearch
        inputRef={searchInputRef}
        fullWidth
        resultsClassName={searchResultsClassName}
        resultsStyle={searchResultsStyle}
      />
      <Link
        to={isAuthenticated ? '/me' : buildLoginPath(location)}
        aria-label={isAuthenticated ? '마이페이지' : '로그인'}
        replace={openPanel !== null || isSearchOpen}
        state={isAuthenticated ? { from: location.pathname + location.search } : undefined}
        onClick={handleNavigateAway}
        data-m-panel-self-close
        className="grid h-full w-control-height flex-none place-content-center border-l border-border text-foreground"
      >
        <FontAwesomeIcon icon={faUser} className="h-[18px] w-[18px]" aria-hidden="true" />
      </Link>
    </div>
  );
}
