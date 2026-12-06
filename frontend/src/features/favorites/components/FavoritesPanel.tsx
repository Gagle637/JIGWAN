import { useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { folderFilterExistsInTree } from '@/features/favorites/folderTree';
import { useFoldersQuery } from '@/features/favorites/queries';
import { useFavoritesStore } from '@/features/favorites/store';
import { cn } from '@/lib/cn';
import { useFloatingPanelStore } from '@/lib/floatingPanelStore';
import { buildLoginPath } from '@/lib/loginRedirect';

import { FolderBuildingList } from './FolderBuildingList';
import { FolderTree } from './FolderTree';

interface FavoritesPanelProps {
  onSelectBuilding: (buildingId: number) => void;
}

export function FavoritesPanel({ onSelectBuilding }: FavoritesPanelProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();
  const isOpen = useFloatingPanelStore((state) => state.openPanel === 'favorites');
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);
  const selectedFolderFilter = useFavoritesStore((state) => state.selectedFolderFilter);
  const setSelectedFolderFilter = useFavoritesStore((state) => state.setSelectedFolderFilter);

  const { data: tree } = useFoldersQuery(isAuthenticated && isOpen);

  useEffect(() => {
    // 다른 기기에서 지운 경우 등: 새로 받은 트리에 고른 폴더 id가 없으면 '전체'로 되돌린다.
    if (!tree) return;
    if (!folderFilterExistsInTree(tree, selectedFolderFilter)) {
      setSelectedFolderFilter('all');
    }
  }, [tree, selectedFolderFilter, setSelectedFolderFilter]);

  if (!isAuthenticated) {
    return (
      <div className="absolute top-14 left-28 z-20">
        <Link
          to={buildLoginPath(location)}
          className="inline-block rounded-md border border-border bg-surface px-3 py-1.5 text-sm text-foreground-muted shadow-sm hover:bg-surface-muted"
        >
          내 건물
        </Link>
      </div>
    );
  }

  return (
    <div className="absolute top-14 left-28 z-20">
      {isOpen && (
        <div className="absolute top-full left-0 mt-2 max-h-[32rem] w-72 overflow-y-auto rounded-md border border-border bg-surface p-3 shadow-sm">
          <FolderTree tree={tree ?? []} />
          {selectedFolderFilter !== 'all' && (
            <>
              <p className="mt-3 text-xs text-foreground-muted">폴더 필터 중에는 즐겨찾기 건물만 보입니다.</p>
              <FolderBuildingList
                folderFilter={selectedFolderFilter}
                tree={tree ?? []}
                onSelectBuilding={onSelectBuilding}
              />
            </>
          )}
        </div>
      )}
      <Button
        variant={isOpen ? 'primary' : 'ghost'}
        size="sm"
        className={cn('shadow-sm', !isOpen && 'border border-border bg-surface')}
        onClick={() => togglePanel('favorites')}
      >
        내 건물
      </Button>
    </div>
  );
}
