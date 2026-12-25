import type { RefObject } from 'react';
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
    <div className="flex h-control-height items-center gap-2">
      <img src={sealHeader} alt="지관" className="h-8 w-auto flex-none" />
      <BuildingSearch inputRef={searchInputRef} fullWidth />
      <Link
        to={isAuthenticated ? '/me' : buildLoginPath(location)}
        aria-label={isAuthenticated ? '마이페이지' : '로그인'}
        className="grid h-12 w-12 flex-none place-content-center border border-border-strong bg-surface text-label font-medium text-foreground-muted hover:text-foreground"
      >
        {isAuthenticated ? '내' : '로그인'}
      </Link>
    </div>
  );
}
