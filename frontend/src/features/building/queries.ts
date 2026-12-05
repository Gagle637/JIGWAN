import { queryOptions, useQuery } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import type { BuildingSearchResponse } from '@/types/building';
import type { Insight, Radius } from '@/types/insight';

export const minSearchQueryLength = 2;

export function insightQueryOptions(buildingId: number, radius: Radius) {
  return queryOptions({
    queryKey: ['insight', buildingId, radius] as const,
    queryFn: ({ signal }) =>
      apiFetch<Insight>(`/api/buildings/${buildingId}/insight`, { params: { radius }, signal }),
    staleTime: 5 * 60 * 1000,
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
