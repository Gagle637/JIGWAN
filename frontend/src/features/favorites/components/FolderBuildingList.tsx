import { useState } from 'react';

import { Button } from '@/components/ui/Button';
import { apiErrorMessage } from '@/features/favorites/apiErrorMessage';
import { flattenFolderTree } from '@/features/favorites/folderTree';
import { useFolderBuildingsQuery, useMoveBuildingsToFolderMutation } from '@/features/favorites/queries';
import { cn } from '@/lib/cn';
import type { FolderFilter } from '@/stores/favoritesStore';
import type { FolderTreeNode, MyBuildingFeature } from '@/types/favorite';

interface FolderBuildingListProps {
  folderFilter: Exclude<FolderFilter, 'all'>;
  tree: FolderTreeNode[];
  onSelectBuilding: (buildingId: number) => void;
}

function buildingDisplayText(feature: MyBuildingFeature): string {
  const { name, address, label } = feature.properties;
  return label ?? name ?? address ?? '이름 없는 건물';
}

export function FolderBuildingList({ folderFilter, tree, onSelectBuilding }: FolderBuildingListProps) {
  const { data } = useFolderBuildingsQuery(folderFilter, true);
  const moveMutation = useMoveBuildingsToFolderMutation();
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [moveTargetValue, setMoveTargetValue] = useState('null');
  const parentOptions = flattenFolderTree(tree);
  const features = data?.features ?? [];

  function toggleSelected(buildingId: number) {
    setSelectedIds((prev) => (prev.includes(buildingId) ? prev.filter((id) => id !== buildingId) : [...prev, buildingId]));
  }

  function handleMove() {
    if (selectedIds.length === 0) return;
    const folderId = moveTargetValue === 'null' ? null : Number(moveTargetValue);
    moveMutation.mutate({ folderId, buildingIds: selectedIds }, { onSuccess: () => setSelectedIds([]) });
  }

  return (
    <div className="mt-2 border-t border-border pt-2">
      {features.length === 0
        ? (
            <p className="text-caption text-foreground-muted">표시된 건물이 없습니다.</p>
          )
        : (
            <ul className="max-h-48 space-y-1 overflow-y-auto">
              {features.map((feature) => (
                <li key={feature.properties.building_id} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    aria-label={`${buildingDisplayText(feature)} 선택`}
                    checked={selectedIds.includes(feature.properties.building_id)}
                    onChange={() => toggleSelected(feature.properties.building_id)}
                  />
                  <button
                    type="button"
                    className={cn('min-w-0 flex-1 truncate text-left text-label text-foreground hover:underline')}
                    onClick={() => onSelectBuilding(feature.properties.building_id)}
                  >
                    {buildingDisplayText(feature)}
                  </button>
                </li>
              ))}
            </ul>
          )}

      {selectedIds.length > 0 && (
        <div className="mt-2 flex items-center gap-1">
          <select
            className="min-w-0 flex-1 border border-border bg-surface px-1 py-1 text-sm text-foreground"
            value={moveTargetValue}
            onChange={(event) => setMoveTargetValue(event.target.value)}
          >
            <option value="null">미분류</option>
            {parentOptions.map((option) => (
              <option key={option.id} value={option.id}>
                {'　'.repeat(option.depth)}
                {option.name}
              </option>
            ))}
          </select>
          <Button size="sm" disabled={moveMutation.isPending} onClick={handleMove}>
            이동
          </Button>
        </div>
      )}
      {moveMutation.isError && <p className="mt-1 text-caption text-danger">{apiErrorMessage(moveMutation.error)}</p>}
    </div>
  );
}
