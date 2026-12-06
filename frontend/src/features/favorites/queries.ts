import type { Query, QueryClient } from '@tanstack/react-query';
import { keepPreviousData, queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import { isFolderOrDescendantDeleted } from '@/features/favorites/folderTree';
import type { FolderFilter } from '@/features/favorites/store';
import { useFavoritesStore } from '@/features/favorites/store';
import {
  favoriteFoldersQueryKeyPrefix,
  insightQueryKeyAllPrefix,
  matchesQueryKeyPrefix,
  meBuildingsQueryKeyPrefix,
} from '@/lib/queryKeys';
import { userScopedQueryMeta } from '@/lib/queryScope';
import type { FolderTreeNode, MyBuildingFeatureCollection } from '@/types/favorite';

interface UseMeBuildingsQueryOptions {
  bbox: string | null;
  folderFilter: FolderFilter;
  enabled: boolean;
}

interface CreateFolderInput {
  name: string;
  color: string | null;
  parent_id: number | null;
}

interface UpdateFolderInput {
  name?: string;
  color?: string | null;
  is_hidden?: boolean;
  parent_id?: number | null;
}

interface MoveBuildingsInput {
  folderId: number | null;
  buildingIds: number[];
}

function matchesPrefix(query: Query, prefix: readonly unknown[]): boolean {
  return matchesQueryKeyPrefix(query.queryKey, prefix);
}

function invalidateFolderTree(queryClient: QueryClient): void {
  queryClient.invalidateQueries({ predicate: (query) => matchesPrefix(query, favoriteFoldersQueryKeyPrefix) });
}

function invalidateMeBuildings(queryClient: QueryClient): void {
  queryClient.invalidateQueries({ predicate: (query) => matchesPrefix(query, meBuildingsQueryKeyPrefix) });
}

function invalidateAllInsight(queryClient: QueryClient): void {
  queryClient.invalidateQueries({ predicate: (query) => matchesPrefix(query, insightQueryKeyAllPrefix) });
}

function folderIdParam(filter: FolderFilter): string | undefined {
  if (filter === 'all') return undefined;
  if (filter === 'unfiled') return 'null';
  return String(filter);
}

export function meBuildingsQueryOptions(bbox: string, folderFilter: FolderFilter) {
  return queryOptions({
    queryKey: [...meBuildingsQueryKeyPrefix, bbox, folderFilter] as const,
    queryFn: ({ signal }) =>
      apiFetch<MyBuildingFeatureCollection>('/api/me/buildings', {
        params: { bbox, folder_id: folderIdParam(folderFilter) },
        signal,
      }),
    meta: userScopedQueryMeta,
  });
}

export function useMeBuildingsQuery({ bbox, folderFilter, enabled }: UseMeBuildingsQueryOptions) {
  return useQuery({
    ...meBuildingsQueryOptions(bbox ?? '', folderFilter),
    enabled: enabled && bbox !== null,
    placeholderData: keepPreviousData,
  });
}

// 폴더 패널의 건물 목록은 지도 화면 범위와 무관하게 폴더 안 건물 전체를 보여준다(bbox 없음).
export function folderBuildingsQueryOptions(folderFilter: FolderFilter) {
  return queryOptions({
    queryKey: [...meBuildingsQueryKeyPrefix, null, folderFilter] as const,
    queryFn: ({ signal }) =>
      apiFetch<MyBuildingFeatureCollection>('/api/me/buildings', {
        params: { folder_id: folderIdParam(folderFilter) },
        signal,
      }),
    meta: userScopedQueryMeta,
  });
}

export function useFolderBuildingsQuery(folderFilter: FolderFilter, enabled: boolean) {
  return useQuery({
    ...folderBuildingsQueryOptions(folderFilter),
    enabled: enabled && folderFilter !== 'all',
  });
}

export function foldersQueryOptions() {
  return queryOptions({
    queryKey: favoriteFoldersQueryKeyPrefix,
    queryFn: ({ signal }) => apiFetch<FolderTreeNode[]>('/api/me/favorites', { signal }),
    meta: userScopedQueryMeta,
  });
}

export function useFoldersQuery(enabled: boolean) {
  return useQuery({ ...foldersQueryOptions(), enabled });
}

export function useCreateFolderMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateFolderInput) =>
      apiFetch<{ id: number }>('/api/me/favorites', { method: 'POST', json: input }),
    onSuccess: () => invalidateFolderTree(queryClient),
  });
}

export function useUpdateFolderMutation(folderId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (patch: UpdateFolderInput) =>
      apiFetch(`/api/me/favorites/${folderId}`, { method: 'PATCH', json: patch }),
    onSuccess: (_data, patch) => {
      invalidateFolderTree(queryClient);
      // color·is_hidden·parent_id는 /api/me/buildings 응답(색·숨김 전파)에 영향을 준다 —
      // 순수 이름 변경(rename)만이면 meBuildings는 그대로 둔다.
      const changesPlacement = 'color' in patch || 'is_hidden' in patch || 'parent_id' in patch;
      if (changesPlacement) invalidateMeBuildings(queryClient);
    },
  });
}

export function useDeleteFolderMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (folderId: number) => apiFetch<void>(`/api/me/favorites/${folderId}`, { method: 'DELETE' }),
    onSuccess: (_data, folderId) => {
      const treeBeforeDelete = queryClient.getQueryData<FolderTreeNode[]>(foldersQueryOptions().queryKey) ?? [];

      invalidateFolderTree(queryClient);
      invalidateMeBuildings(queryClient);
      invalidateAllInsight(queryClient);

      const selectedFilter = useFavoritesStore.getState().selectedFolderFilter;
      if (isFolderOrDescendantDeleted(treeBeforeDelete, folderId, selectedFilter)) {
        useFavoritesStore.getState().setSelectedFolderFilter('all');
      }
    },
  });
}

export function useMoveBuildingsToFolderMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ folderId, buildingIds }: MoveBuildingsInput) =>
      apiFetch<{ moved: number }>(`/api/me/favorites/${folderId ?? 'null'}/buildings`, {
        method: 'POST',
        json: { building_ids: buildingIds },
      }),
    onSuccess: () => {
      invalidateFolderTree(queryClient);
      invalidateMeBuildings(queryClient);
      invalidateAllInsight(queryClient);
    },
  });
}
