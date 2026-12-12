import { useEffect, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { invalidateInsight, invalidateReportList, useReportDetailQuery } from '@/features/report/queries';
import { useReportSelection } from '@/features/report/useReportSelection';
import { useToastStore } from '@/stores/toastStore';
import type { ReportStatus } from '@/types/report';

interface TrackedReportWatcherProps {
  reportId: number;
  buildingId: number;
  onOpen: (buildingId: number, reportId: number) => void;
  onResolved: (reportId: number) => void;
}

export function TrackedReportWatcher({ reportId, buildingId, onOpen, onResolved }: TrackedReportWatcherProps) {
  const queryClient = useQueryClient();
  const { reportId: openReportId } = useReportSelection();
  const { data } = useReportDetailQuery(reportId, true);
  // 생성 중 목록에서 왔다는 것 자체가 직전 상태이므로 generating으로 시작한다. 그래야 첫
  // 상세 응답이 이미 ready/failed여도(목록을 받은 직후 끝난 경우) 알림이 뜬다.
  const previousStatusRef = useRef<ReportStatus>('generating');
  const resolvedRef = useRef(false);

  useEffect(() => {
    if (!data || resolvedRef.current || previousStatusRef.current !== 'generating' || data.status === 'generating') {
      if (data) previousStatusRef.current = data.status;
      return;
    }
    resolvedRef.current = true;
    previousStatusRef.current = data.status;

    invalidateReportList(queryClient, buildingId);
    invalidateInsight(queryClient, buildingId);

    if (openReportId !== reportId) {
      const ready = data.status === 'ready';
      useToastStore.getState().push({
        key: `report:${reportId}`,
        tone: ready ? 'success' : 'error',
        message: ready ? '리포트가 완성됐어요' : '리포트를 만들지 못했어요',
        actionLabel: ready ? '열기' : '보기',
        onAction: () => onOpen(buildingId, reportId),
      });
    }
    onResolved(reportId);
  }, [data, buildingId, reportId, openReportId, onOpen, onResolved, queryClient]);

  return null;
}
