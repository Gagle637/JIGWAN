import type { RefObject } from 'react';
import { faUser } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import sealHeader from '@/assets/brand/jigwan-seal-128.png';
import { BuildingSearch } from '@/features/building/components/BuildingSearch';
import { buildLoginPath } from '@/lib/loginRedirect';

interface MobileSearchBarProps {
  searchInputRef: RefObject<HTMLInputElement | null>;
}

export function MobileSearchBar({ searchInputRef }: MobileSearchBarProps) {
  const location = useLocation();
  const isAuthenticated = useIsAuthenticated();

  return (
    <div className="flex h-control-height items-center border border-border-strong bg-surface">
      <Link to="/" aria-label="지관 처음 화면" className="ml-[7px] mr-1.5 flex-none">
        <img src={sealHeader} alt="" className="size-seal-min" />
      </Link>
      <BuildingSearch inputRef={searchInputRef} fullWidth />
      <Link
        to={isAuthenticated ? '/me' : buildLoginPath(location)}
        aria-label={isAuthenticated ? '마이페이지' : '로그인'}
        className="grid h-full w-control-height flex-none place-content-center border-l border-border text-foreground"
      >
        <FontAwesomeIcon icon={faUser} className="h-[18px] w-[18px]" aria-hidden="true" />
      </Link>
    </div>
  );
}
