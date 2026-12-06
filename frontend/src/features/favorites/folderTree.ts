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

export function folderFilterExistsInTree(tree: FolderTreeNode[], filter: FolderFilter): boolean {
  if (typeof filter !== 'number') return true;
  return findFolder(tree, filter) !== null;
}
