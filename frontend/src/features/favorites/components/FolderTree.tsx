import { isRealFolderNode } from '@/features/favorites/folderTree';
import { cn } from '@/lib/cn';
import { useFavoritesStore } from '@/stores/favoritesStore';
import type { FolderTreeNode } from '@/types/favorite';

import { CreateFolderForm } from './CreateFolderForm';
import { FolderRow } from './FolderRow';

interface FolderTreeProps {
  tree: FolderTreeNode[];
}

export function FolderTree({ tree }: FolderTreeProps) {
  const selectedFolderFilter = useFavoritesStore((state) => state.selectedFolderFilter);
  const setSelectedFolderFilter = useFavoritesStore((state) => state.setSelectedFolderFilter);
  const realFolders = tree.filter(isRealFolderNode);
  const unfiled = tree.find((node) => node.id === null);

  return (
    <div>
      <button
        type="button"
        className={cn(
          'flex h-7 w-full items-center px-2 text-left text-label',
          selectedFolderFilter === 'all'
            ? 'bg-primary text-primary-foreground'
            : 'text-foreground hover:bg-surface-muted',
        )}
        onClick={() => setSelectedFolderFilter('all')}
      >
        전체
      </button>

      <ul className="mt-1 space-y-0.5">
        {realFolders.map((folder) => (
          <FolderRow key={folder.id} folder={folder} depth={0} tree={tree} />
        ))}
      </ul>

      {unfiled && (
        <button
          type="button"
          className={cn(
            'mt-1 flex h-7 w-full items-center gap-1 px-2 text-left text-label',
            selectedFolderFilter === 'unfiled'
              ? 'bg-primary text-primary-foreground'
              : 'text-foreground hover:bg-surface-muted',
          )}
          onClick={() => setSelectedFolderFilter('unfiled')}
        >
          <span className="min-w-0 flex-1 truncate">{unfiled.name}</span>
          <span className="flex-shrink-0 text-caption opacity-80">({unfiled.building_count})</span>
          <span aria-hidden="true" className="h-6 w-6 flex-shrink-0" />
        </button>
      )}

      <div className="mt-2 border-t border-border pt-1">
        <CreateFolderForm tree={tree} />
      </div>
    </div>
  );
}
