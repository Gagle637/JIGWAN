import type { Query, QueryClient } from '@tanstack/react-query';
import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import { insightQueryKeyPrefix, matchesQueryKeyPrefix, meBuildingsQueryKeyPrefix } from '@/lib/queryKeys';
import { userScopedQueryMeta } from '@/lib/queryScope';
import type { BuildingSearchResponse } from '@/types/building';
import type { Mark } from '@/types/favorite';
import type { Insight, Radius } from '@/types/insight';

import { emptyMark } from './mergeMark';

export const minSearchQueryLength = 2;

function matchesPrefix(query: Query, prefix: readonly unknown[]): boolean {
  return matchesQueryKeyPrefix(query.queryKey, prefix);
}

// PUT·DELETE 응답(전체 Mark)으로 그 건물의 insight 캐시 전부(반경마다 하나씩)를 바로
// 고친다. invalidate 후 다시 받아올 때까지 기다리면, 그 틈에 다른 필드를 저장했을 때
// mergeMark가 옛 my를 읽어 방금 저장한 필드를 지워버린다.
function patchInsightMy(queryClient: QueryClient, buildingId: number, mark: Mark): void {
  queryClient.setQueriesData<Insight>(
    { predicate: (query) => matchesPrefix(query, insightQueryKeyPrefix(buildingId)) },
    (previous) => {
      if (!previous) return previous;
      return { ...previous, my: { ...mark, report_count: previous.my?.report_count ?? 0 } };
    },
  );
}

function invalidateMeBuildings(queryClient: QueryClient): void {
  queryClient.invalidateQueries({ predicate: (query) => matchesPrefix(query, meBuildingsQueryKeyPrefix) });
}

export function insightQueryOptions(buildingId: number, radius: Radius) {
  return queryOptions({
    queryKey: [...insightQueryKeyPrefix(buildingId), radius] as const,
    queryFn: ({ signal }) =>
      apiFetch<Insight>(`/api/buildings/${buildingId}/insight`, { params: { radius }, signal }),
    staleTime: 5 * 60 * 1000,
    // insight.my가 로그인 사용자마다 달라진다 — useSessionQuerySync가 로그인·로그아웃 시
    // 이 메타로 태그된 쿼리만 지우거나 다시 받는다.
    meta: userScopedQueryMeta,
  });
}

export function useInsightQuery(buildingId: number | null, radius: Radius) {
  return useQuery({
    ...insightQueryOptions(buildingId ?? 0, radius),
    enabled: buildingId !== null,
    placeholderData: (previousData, previousQuery) => {
      const previousBuildingId = previousQuery?.queryKey[1];
      return previousBuildingId === buildingId ? previousData : undefined;
    },
  });
}

export function buildingSearchQueryOptions(q: string) {
  return queryOptions({
    queryKey: ['buildingSearch', q] as const,
    queryFn: ({ signal }) =>
      apiFetch<BuildingSearchResponse>('/api/buildings/search', { params: { q }, signal }),
    staleTime: 60 * 1000,
  });
}

export function useBuildingSearchQuery(q: string) {
  return useQuery({
    ...buildingSearchQueryOptions(q),
    enabled: q.length >= minSearchQueryLength,
  });
}

export function useSaveMarkMutation(buildingId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (mark: Mark) =>
      apiFetch<Mark>(`/api/buildings/${buildingId}/mark`, { method: 'PUT', json: mark }),
    onSuccess: (savedMark) => {
      patchInsightMy(queryClient, buildingId, savedMark);
      invalidateMeBuildings(queryClient);
    },
  });
}

export function useDeleteMarkMutation(buildingId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<void>(`/api/buildings/${buildingId}/mark`, { method: 'DELETE' }),
    onSuccess: () => {
      patchInsightMy(queryClient, buildingId, emptyMark);
      invalidateMeBuildings(queryClient);
    },
  });
}
