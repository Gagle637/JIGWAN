import { isRealFolderNode } from '@/features/favorites/folderTree';
import { useFavoritesStore } from '@/features/favorites/store';
import { cn } from '@/lib/cn';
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
          'block w-full rounded-md px-2 py-1 text-left text-sm',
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
            'mt-1 block w-full rounded-md px-2 py-1 text-left text-sm',
            selectedFolderFilter === 'unfiled'
              ? 'bg-primary text-primary-foreground'
              : 'text-foreground hover:bg-surface-muted',
          )}
          onClick={() => setSelectedFolderFilter('unfiled')}
        >
          {unfiled.name} ({unfiled.building_count})
        </button>
      )}

      <div className="mt-2">
        <CreateFolderForm tree={tree} />
      </div>
    </div>
  );
}
