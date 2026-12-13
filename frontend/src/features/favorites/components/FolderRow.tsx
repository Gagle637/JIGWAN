import { useState } from 'react';
import { faEye, faEyeSlash, faPalette, faPen, faRightLeft, faTrash } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { ColorSwatchPicker } from '@/components/ui/ColorSwatchPicker';
import { Confirm } from '@/components/ui/popup/Confirm';
import { apiErrorMessage } from '@/features/favorites/apiErrorMessage';
import { flattenFolderTree } from '@/features/favorites/folderTree';
import { useDeleteFolderMutation, useUpdateFolderMutation } from '@/features/favorites/queries';
import { cn } from '@/lib/cn';
import { favoriteColorName, favoritePaletteColors } from '@/lib/favoriteColors';
import { useFavoritesStore } from '@/stores/favoritesStore';
import type { FavoriteFolderNode, FolderTreeNode } from '@/types/favorite';

interface FolderRowProps {
  folder: FavoriteFolderNode;
  depth: number;
  tree: FolderTreeNode[];
}

const iconButtonClass = 'p-1 text-foreground-muted hover:bg-surface-muted';

export function FolderRow({ folder, depth, tree }: FolderRowProps) {
  const selectedFolderFilter = useFavoritesStore((state) => state.selectedFolderFilter);
  const setSelectedFolderFilter = useFavoritesStore((state) => state.setSelectedFolderFilter);
  const updateMutation = useUpdateFolderMutation(folder.id);
  const deleteMutation = useDeleteFolderMutation((deletedFolderId) => {
    if (useFavoritesStore.getState().selectedFolderFilter === deletedFolderId) {
      useFavoritesStore.getState().setSelectedFolderFilter('all');
    }
  });

  const [nameDraft, setNameDraft] = useState(folder.name);
  const [isEditingName, setIsEditingName] = useState(false);
  const [isPickingColor, setIsPickingColor] = useState(false);
  const [isPickingParent, setIsPickingParent] = useState(false);
  const [deleteConfirming, setDeleteConfirming] = useState(false);

  const isSelected = selectedFolderFilter === folder.id;
  const error = updateMutation.error ?? deleteMutation.error;
  const parentOptions = flattenFolderTree(tree);

  function submitName() {
    const trimmed = nameDraft.trim();
    if (trimmed && trimmed !== folder.name) {
      updateMutation.mutate({ name: trimmed });
    }
    setIsEditingName(false);
  }

  return (
    <li>
      <div
        className={cn(
          'group flex items-center gap-1 px-2 py-1',
          isSelected ? 'bg-primary text-primary-foreground' : 'text-foreground hover:bg-surface-muted',
        )}
        style={{ paddingLeft: `${depth * 16 + 8}px` }}
      >
        {isEditingName
          ? (
              <input
                autoFocus
                className="min-w-0 flex-1 rounded border border-border bg-surface px-1 text-sm text-foreground"
                value={nameDraft}
                onChange={(event) => setNameDraft(event.target.value)}
                onBlur={submitName}
                onKeyDown={(event) => event.key === 'Enter' && submitName()}
              />
            )
          : (
              <button type="button" className="min-w-0 flex-1 truncate text-left text-label" onClick={() => setSelectedFolderFilter(folder.id)}>
                {folder.color && (
                  <span
                    role="img"
                    aria-label={favoriteColorName(folder.color)}
                    title={favoriteColorName(folder.color)}
                    className="mr-1 inline-block h-2 w-2 rounded-full border border-border-strong align-middle"
                    style={{ backgroundColor: folder.color }}
                  />
                )}
                {folder.name}
              </button>
            )}
        <span className="flex-shrink-0 text-caption opacity-80">({folder.building_count})</span>

        <div
          className={cn(
            'flex flex-shrink-0 items-center gap-1 opacity-0 group-hover:opacity-100 group-focus-within:opacity-100',
            (isSelected || deleteConfirming) && 'opacity-100',
          )}
        >
          <button type="button" aria-label="이름 바꾸기" className={iconButtonClass} onClick={() => setIsEditingName(true)}>
            <FontAwesomeIcon icon={faPen} className="h-3 w-3" />
          </button>
          <button type="button" aria-label="색 바꾸기" className={iconButtonClass} onClick={() => setIsPickingColor((prev) => !prev)}>
            <FontAwesomeIcon icon={faPalette} className="h-3 w-3" />
          </button>
          <button
            type="button"
            aria-label={folder.is_hidden ? '폴더 보이기' : '폴더 숨기기'}
            className={iconButtonClass}
            onClick={() => updateMutation.mutate({ is_hidden: !folder.is_hidden })}
          >
            <FontAwesomeIcon icon={folder.is_hidden ? faEyeSlash : faEye} className="h-3 w-3" />
          </button>
          <button
            type="button"
            aria-label="다른 폴더로 옮기기"
            className={iconButtonClass}
            onClick={() => setIsPickingParent((prev) => !prev)}
          >
            <FontAwesomeIcon icon={faRightLeft} className="h-3 w-3" />
          </button>
          <button
            type="button"
            aria-label="폴더 삭제"
            className={iconButtonClass}
            onClick={() => setDeleteConfirming(true)}
          >
            <FontAwesomeIcon icon={faTrash} className="h-3 w-3" />
          </button>
        </div>
      </div>

      <Confirm
        open={deleteConfirming}
        onConfirm={() => deleteMutation.mutate(folder.id, { onSuccess: () => setDeleteConfirming(false) })}
        onCancel={() => {
          setDeleteConfirming(false);
          deleteMutation.reset();
        }}
        title="폴더를 삭제할까요?"
        description="하위 폴더와 건물은 상위 폴더로 옮겨져요."
        confirmLabel="삭제"
        variant="danger"
        pending={deleteMutation.isPending}
        error={deleteMutation.isError ? apiErrorMessage(deleteMutation.error) : null}
      />
      {error && <p className="ml-2 text-caption text-danger">{apiErrorMessage(error)}</p>}

      {isPickingColor && (
        <div className="ml-2 mt-1">
          <ColorSwatchPicker
            colors={favoritePaletteColors}
            value={folder.color}
            onChange={(color) => {
              updateMutation.mutate({ color });
              setIsPickingColor(false);
            }}
          />
        </div>
      )}

      {isPickingParent && (
        <select
          className="ml-2 mt-1 border border-border bg-surface px-1 text-sm text-foreground"
          defaultValue=""
          onChange={(event) => {
            const value = event.target.value;
            updateMutation.mutate({ parent_id: value === '' ? null : Number(value) });
            setIsPickingParent(false);
          }}
        >
          <option value="">최상위</option>
          {parentOptions.map((option) => (
            <option key={option.id} value={option.id}>
              {'　'.repeat(option.depth)}
              {option.name}
            </option>
          ))}
        </select>
      )}

      {folder.children.length > 0 && (
        <ul className="space-y-0.5">
          {folder.children.map((child) => (
            <FolderRow key={child.id} folder={child} depth={depth + 1} tree={tree} />
          ))}
        </ul>
      )}
    </li>
  );
}
