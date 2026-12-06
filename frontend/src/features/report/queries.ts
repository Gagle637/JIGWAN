import type { Query, QueryClient } from '@tanstack/react-query';
import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import {
  insightQueryKeyPrefix,
  matchesQueryKeyPrefix,
  meReportsGeneratingQueryKey,
  reportDetailQueryKey,
  reportListQueryKey,
} from '@/lib/queryKeys';
import { userScopedQueryMeta } from '@/lib/queryScope';
import type { CreateReportInput, ReportDetail, ReportListItem, ReportTrackingItem } from '@/types/report';

import { nextPollDelayMs } from './pollInterval';

function matchesPrefix(query: Query, prefix: readonly unknown[]): boolean {
  return matchesQueryKeyPrefix(query.queryKey, prefix);
}

function hasGeneratingItem(list: ReportListItem[] | undefined): boolean {
  return list?.some((item) => item.status === 'generating') ?? false;
}

export function invalidateReportList(queryClient: QueryClient, buildingId: number): void {
  queryClient.invalidateQueries({
    predicate: (query) => matchesPrefix(query, reportListQueryKey(buildingId)),
  });
}

export function invalidateInsight(queryClient: QueryClient, buildingId: number): void {
  queryClient.invalidateQueries({
    predicate: (query) => matchesPrefix(query, insightQueryKeyPrefix(buildingId)),
  });
}

export function invalidateGeneratingReports(queryClient: QueryClient): void {
  queryClient.invalidateQueries({ queryKey: meReportsGeneratingQueryKey });
}

export function reportListQueryOptions(buildingId: number) {
  return queryOptions({
    queryKey: reportListQueryKey(buildingId),
    queryFn: ({ signal }) =>
      apiFetch<ReportListItem[]>(`/api/buildings/${buildingId}/reports`, { signal }),
    meta: userScopedQueryMeta,
  });
}

export function useReportListQuery(buildingId: number, enabled: boolean) {
  return useQuery({
    ...reportListQueryOptions(buildingId),
    enabled,
    // 생성 중인 리포트를 걸어 두고 목록으로 돌아온 사용자도 완료를 바로 보게 한다.
    refetchInterval: (query) => (hasGeneratingItem(query.state.data) ? 10000 : false),
  });
}

export function reportDetailQueryOptions(reportId: number) {
  return queryOptions({
    queryKey: reportDetailQueryKey(reportId),
    queryFn: ({ signal }) => apiFetch<ReportDetail>(`/api/reports/${reportId}`, { signal }),
    meta: userScopedQueryMeta,
    // ready·failed는 다시 바뀌지 않으니 창 포커스마다 다시 받지 않는다.
    staleTime: (query) => (query.state.data?.status === 'generating' ? 0 : Infinity),
  });
}

export function useReportDetailQuery(reportId: number, enabled: boolean) {
  return useQuery({
    ...reportDetailQueryOptions(reportId),
    enabled,
    refetchInterval: (query) =>
      query.state.data?.status === 'generating' ? nextPollDelayMs(query.state.dataUpdateCount) : false,
  });
}

export function meReportsGeneratingQueryOptions() {
  return queryOptions({
    queryKey: meReportsGeneratingQueryKey,
    queryFn: ({ signal }) =>
      apiFetch<ReportTrackingItem[]>('/api/me/reports', { params: { status: 'generating' }, signal }),
    meta: userScopedQueryMeta,
  });
}

export function useGeneratingReportsQuery(enabled: boolean) {
  return useQuery({ ...meReportsGeneratingQueryOptions(), enabled });
}

export function useCreateReportMutation(buildingId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateReportInput) =>
      apiFetch<{ report_id: number; status: string }>(`/api/buildings/${buildingId}/reports`, {
        method: 'POST',
        json: input,
      }),
    onSuccess: () => {
      invalidateReportList(queryClient, buildingId);
      invalidateInsight(queryClient, buildingId);
      invalidateGeneratingReports(queryClient);
    },
  });
}

export function useDeleteReportMutation(buildingId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reportId: number) => apiFetch<void>(`/api/reports/${reportId}`, { method: 'DELETE' }),
    onSuccess: () => {
      invalidateReportList(queryClient, buildingId);
      invalidateInsight(queryClient, buildingId);
    },
  });
}
