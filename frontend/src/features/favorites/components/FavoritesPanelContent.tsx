import { useEffect } from 'react';

import { folderFilterExistsInTree } from '@/features/favorites/folderTree';
import { useFoldersQuery } from '@/features/favorites/queries';
import { useFavoritesStore } from '@/stores/favoritesStore';

import { FolderBuildingList } from './FolderBuildingList';
import { FolderTree } from './FolderTree';

interface FavoritesPanelContentProps {
  isOpen: boolean;
  onSelectBuilding: (buildingId: number) => void;
}

export function FavoritesPanelContent({ isOpen, onSelectBuilding }: FavoritesPanelContentProps) {
  const selectedFolderFilter = useFavoritesStore((state) => state.selectedFolderFilter);
  const setSelectedFolderFilter = useFavoritesStore((state) => state.setSelectedFolderFilter);
  const { data: tree } = useFoldersQuery(isOpen);

  useEffect(() => {
    // 다른 기기에서 지운 경우 등: 새로 받은 트리에 고른 폴더 id가 없으면 '전체'로 되돌린다.
    if (!tree) return;
    if (!folderFilterExistsInTree(tree, selectedFolderFilter)) {
      setSelectedFolderFilter('all');
    }
  }, [tree, selectedFolderFilter, setSelectedFolderFilter]);

  return (
    <>
      <FolderTree tree={tree ?? []} />
      {selectedFolderFilter !== 'all' && (
        <>
          <p className="mt-3 text-caption text-foreground-muted">폴더 필터 중에는 즐겨찾기 건물만 보입니다.</p>
          <FolderBuildingList
            folderFilter={selectedFolderFilter}
            tree={tree ?? []}
            onSelectBuilding={onSelectBuilding}
          />
        </>
      )}
    </>
  );
}
