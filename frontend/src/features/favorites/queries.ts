import { keepPreviousData, queryOptions, useQuery } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import { meBuildingsQueryKeyPrefix } from '@/lib/queryKeys';
import { userScopedQueryMeta } from '@/lib/queryScope';
import type { MyBuildingFeatureCollection } from '@/types/favorite';

interface UseMeBuildingsQueryOptions {
  bbox: string | null;
  enabled: boolean;
}

export function meBuildingsQueryOptions(bbox: string) {
  return queryOptions({
    queryKey: [...meBuildingsQueryKeyPrefix, bbox] as const,
    queryFn: ({ signal }) =>
      apiFetch<MyBuildingFeatureCollection>('/api/me/buildings', { params: { bbox }, signal }),
    meta: userScopedQueryMeta,
  });
}

export function useMeBuildingsQuery({ bbox, enabled }: UseMeBuildingsQueryOptions) {
  return useQuery({
    ...meBuildingsQueryOptions(bbox ?? ''),
    enabled: enabled && bbox !== null,
    placeholderData: keepPreviousData,
  });
}
