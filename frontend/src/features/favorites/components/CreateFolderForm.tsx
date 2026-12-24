import { useState } from 'react';
import { faPlus } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { apiErrorMessage } from '@/features/favorites/apiErrorMessage';
import { flattenFolderTree } from '@/features/favorites/folderTree';
import { useCreateFolderMutation } from '@/features/favorites/queries';
import type { FolderTreeNode } from '@/types/favorite';

interface CreateFolderFormProps {
  tree: FolderTreeNode[];
}

export function CreateFolderForm({ tree }: CreateFolderFormProps) {
  const createMutation = useCreateFolderMutation();
  const [isOpen, setIsOpen] = useState(false);
  const [name, setName] = useState('');
  const [parentId, setParentId] = useState('');
  const parentOptions = flattenFolderTree(tree);

  function handleSubmit() {
    const trimmed = name.trim();
    if (!trimmed) return;
    createMutation.mutate(
      { name: trimmed, color: null, parent_id: parentId === '' ? null : Number(parentId) },
      {
        onSuccess: () => {
          setName('');
          setParentId('');
          setIsOpen(false);
        },
      },
    );
  }

  if (!isOpen) {
    return (
      <Button
        variant="ghost"
        size="sm"
        className="flex h-7 w-full items-center rounded-none px-2 text-left font-normal text-label"
        onClick={() => setIsOpen(true)}
      >
        <FontAwesomeIcon icon={faPlus} className="mr-1 h-3 w-3" />
        폴더 추가
      </Button>
    );
  }

  return (
    <div className="space-y-1">
      <Input
        size="sm"
        className="w-full"
        placeholder="폴더 이름"
        value={name}
        onChange={(event) => setName(event.target.value)}
        autoFocus
      />
      <select
        className="w-full border border-border bg-surface px-1 py-1 text-sm text-foreground"
        value={parentId}
        onChange={(event) => setParentId(event.target.value)}
      >
        <option value="">최상위</option>
        {parentOptions.map((option) => (
          <option key={option.id} value={option.id}>
            {'　'.repeat(option.depth)}
            {option.name}
          </option>
        ))}
      </select>
      {createMutation.isError && <p className="text-caption text-danger">{apiErrorMessage(createMutation.error)}</p>}
      <div className="flex gap-1">
        <Button size="sm" className="flex-1" disabled={createMutation.isPending} onClick={handleSubmit}>
          만들기
        </Button>
        <Button variant="ghost" size="sm" onClick={() => setIsOpen(false)}>
          취소
        </Button>
      </div>
    </div>
  );
}
