import { queryOptions, useQuery } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import { userScopedQueryMeta } from '@/lib/queryScope';
import type { BuildingSearchResponse } from '@/types/building';
import type { Insight, Radius } from '@/types/insight';

export const minSearchQueryLength = 2;

export function insightQueryOptions(buildingId: number, radius: Radius) {
  return queryOptions({
    queryKey: ['insight', buildingId, radius] as const,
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
