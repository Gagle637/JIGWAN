import type { Query, QueryClient } from '@tanstack/react-query';
import { keepPreviousData, queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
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

// 지운 폴더 키의 쿼리(지도용 bbox 버전, 목록용 bbox 없는 버전)를 invalidate보다 먼저 캐시에서
// 아예 빼야 한다 — 그래야 선택이 바뀌기 전에 아직 그 키를 보고 있는 활성 쿼리를
// invalidateQueries가 다시 받아와 지운 id로 서버까지 요청을 보내는 일이 없다.
function removeMeBuildingsQueriesForFolder(queryClient: QueryClient, folderId: number): void {
  queryClient.removeQueries({
    predicate: (query) => matchesPrefix(query, meBuildingsQueryKeyPrefix) && query.queryKey[2] === folderId,
  });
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
      removeMeBuildingsQueriesForFolder(queryClient, folderId);

      // 선택을 먼저 '전체'로 되돌린 다음 invalidate해야, 지운 폴더 id로 나가는
      // /api/me/buildings?folder_id= 재요청(지도용·목록용)이 서버에 404로 남지 않는다.
      if (useFavoritesStore.getState().selectedFolderFilter === folderId) {
        useFavoritesStore.getState().setSelectedFolderFilter('all');
      }

      invalidateFolderTree(queryClient);
      invalidateMeBuildings(queryClient);
      invalidateAllInsight(queryClient);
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
