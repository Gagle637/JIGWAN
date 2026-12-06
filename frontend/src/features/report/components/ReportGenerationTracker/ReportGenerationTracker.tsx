import { useEffect, useState } from 'react';

import { useIsAuthenticated } from '@/api/session';
import { useGeneratingReportsQuery } from '@/features/report/queries';

import { TrackedReportWatcher } from './TrackedReportWatcher';

interface ReportGenerationTrackerProps {
  onOpen: (buildingId: number, reportId: number) => void;
}

type TrackedReports = Record<number, number>;

export function ReportGenerationTracker({ onOpen }: ReportGenerationTrackerProps) {
  const isAuthenticated = useIsAuthenticated();
  const { data } = useGeneratingReportsQuery(isAuthenticated);
  const [tracked, setTracked] = useState<TrackedReports>({});

  useEffect(() => {
    if (!data) return;
    setTracked((prev) => {
      const next = { ...prev };
      let changed = false;
      for (const item of data) {
        if (!(item.id in next)) {
          next[item.id] = item.building_id;
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [data]);

  useEffect(() => {
    if (!isAuthenticated) setTracked({});
  }, [isAuthenticated]);

  function handleResolved(reportId: number) {
    setTracked((prev) => {
      if (!(reportId in prev)) return prev;
      const next = { ...prev };
      delete next[reportId];
      return next;
    });
  }

  return (
    <>
      {Object.entries(tracked).map(([reportId, buildingId]) => (
        <TrackedReportWatcher
          key={reportId}
          reportId={Number(reportId)}
          buildingId={buildingId}
          onOpen={onOpen}
          onResolved={handleResolved}
        />
      ))}
    </>
  );
}
