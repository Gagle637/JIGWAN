import type { FolderFilter } from '@/features/favorites/store';
import type { FavoriteFolderNode, FolderTreeNode } from '@/types/favorite';

export interface FlatFolderOption {
  id: number;
  name: string;
  depth: number;
}

export function isRealFolderNode(node: FolderTreeNode): node is FavoriteFolderNode {
  return node.id !== null;
}

export function flattenFolderTree(tree: FolderTreeNode[]): FlatFolderOption[] {
  const result: FlatFolderOption[] = [];

  function visit(node: FolderTreeNode, depth: number) {
    if (node.id === null) return;
    result.push({ id: node.id, name: node.name, depth });
    for (const child of node.children) visit(child, depth + 1);
  }

  for (const node of tree) visit(node, 0);
  return result;
}

function findFolder(tree: FolderTreeNode[], folderId: number): FolderTreeNode | null {
  for (const node of tree) {
    if (node.id === folderId) return node;
    const found = findFolder(node.children, folderId);
    if (found) return found;
  }
  return null;
}

function containsFolderId(node: FolderTreeNode, folderId: number): boolean {
  if (node.id === folderId) return true;
  return node.children.some((child) => containsFolderId(child, folderId));
}

// 삭제한 폴더가 고른 폴더 자신이거나 그 상위 폴더인지(= 고른 폴더가 삭제한 폴더의 하위인지)
// 삭제 전 트리에서 확인한다. 하위 폴더는 삭제 시 삭제한 폴더의 부모로 옮겨질 뿐 지워지지
// 않으므로, 트리에 남아있는지만으로는 "상위가 지워졌다"는 경우를 잡을 수 없다.
export function isFolderOrDescendantDeleted(
  treeBeforeDelete: FolderTreeNode[],
  deletedFolderId: number,
  selectedFilter: FolderFilter,
): boolean {
  if (typeof selectedFilter !== 'number') return false;
  if (selectedFilter === deletedFolderId) return true;
  const deletedNode = findFolder(treeBeforeDelete, deletedFolderId);
  if (!deletedNode) return false;
  return containsFolderId(deletedNode, selectedFilter);
}

export function folderFilterExistsInTree(tree: FolderTreeNode[], filter: FolderFilter): boolean {
  if (typeof filter !== 'number') return true;
  return findFolder(tree, filter) !== null;
}
