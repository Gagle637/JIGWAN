import type { RefObject } from 'react';
import { faUser } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import sealHeader from '@/assets/brand/jigwan-seal-128.png';
import { BuildingSearch } from '@/features/building/components/BuildingSearch';
import { buildLoginPath } from '@/lib/loginRedirect';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

interface MobileSearchBarProps {
  searchInputRef: RefObject<HTMLInputElement | null>;
}

export function MobileSearchBar({ searchInputRef }: MobileSearchBarProps) {
  const location = useLocation();
  const isAuthenticated = useIsAuthenticated();
  const openPanel = useFloatingPanelStore((state) => state.openPanel);
  const setOpenPanel = useFloatingPanelStore((state) => state.setOpenPanel);

  // 패널이 열린 채 다른 화면으로 이동하면 replace로 그 칸을 바로 치환한다 — navigate(-1)과
  // 이동이 겹치면(go(-1)이 비동기라) 순서가 꼬일 수 있어 닫기를 따로 안 부른다.
  function handleNavigateAway() {
    if (openPanel !== null) setOpenPanel(null);
  }

  return (
    <div className="flex h-control-height items-center border border-border-strong bg-surface">
      <Link
        to="/"
        aria-label="지관 처음 화면"
        replace={openPanel !== null}
        onClick={handleNavigateAway}
        data-m-panel-self-close
        className="ml-[7px] mr-1.5 flex-none"
      >
        <img src={sealHeader} alt="" className="size-seal-min" />
      </Link>
      <BuildingSearch inputRef={searchInputRef} fullWidth />
      <Link
        to={isAuthenticated ? '/me' : buildLoginPath(location)}
        aria-label={isAuthenticated ? '마이페이지' : '로그인'}
        replace={openPanel !== null}
        onClick={handleNavigateAway}
        data-m-panel-self-close
        className="grid h-full w-control-height flex-none place-content-center border-l border-border text-foreground"
      >
        <FontAwesomeIcon icon={faUser} className="h-[18px] w-[18px]" aria-hidden="true" />
      </Link>
    </div>
  );
}
