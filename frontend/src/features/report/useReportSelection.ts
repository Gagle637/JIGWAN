import { useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';

interface OpenReportOptions {
  replace?: boolean;
}

function parseReportId(value: string | null): number | null {
  if (value === null) return null;
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function useReportSelection() {
  const [searchParams, setSearchParams] = useSearchParams();
  const reportId = parseReportId(searchParams.get('report'));

  const openReport = useCallback(
    (id: number, options?: OpenReportOptions) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('report', String(id));
          return next;
        },
        { replace: options?.replace ?? false },
      );
    },
    [setSearchParams],
  );

  const closeReport = useCallback(() => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.delete('report');
        return next;
      },
      { replace: true },
    );
  }, [setSearchParams]);

  return { reportId, openReport, closeReport };
}
