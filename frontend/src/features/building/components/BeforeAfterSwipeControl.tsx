import { useRef } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import type { ChangeComparePeriod } from '@/types/insight';

const keyboardStepPct = 2;

const compareYearOffset: Record<ChangeComparePeriod, number> = {
  '1y': 1,
  '2y': 2,
  '3y': 3,
};

function seasonLabelFromStartMonth(month: number): string | null {
  if (month === 3) return '봄';
  if (month === 6) return '여름';
  if (month === 9) return '가을';
  if (month === 12) return '겨울';
  return null;
}

function formatPeriodLabel(satellitePeriod: string | null, yearOffset: number): string | null {
  if (!satellitePeriod) return null;
  const [startStr] = satellitePeriod.split('/');
  const [yearStr, monthStr] = startStr.split('-');
  const season = seasonLabelFromStartMonth(Number(monthStr));
  if (!season) return null;
  return `${Number(yearStr) - yearOffset}년 ${season}`;
}

export function BeforeAfterSwipeControl() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const isOpen = useBeforeAfterSwipeStore((state) => state.isOpen);
  const comparePeriod = useBeforeAfterSwipeStore((state) => state.comparePeriod);
  const positionPct = useBeforeAfterSwipeStore((state) => state.positionPct);
  const setPositionPct = useBeforeAfterSwipeStore((state) => state.setPositionPct);
  const containerRef = useRef<HTMLDivElement>(null);

  if (!isOpen || !comparePeriod) return null;

  function updateFromClientX(clientX: number) {
    const container = containerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    setPositionPct(((clientX - rect.left) / rect.width) * 100);
  }

  const satellitePeriod = insight?.as_of.satellite_period ?? null;
  const afterLabel = formatPeriodLabel(satellitePeriod, 0);
  const beforeLabel = formatPeriodLabel(satellitePeriod, compareYearOffset[comparePeriod]);

  return (
    <div ref={containerRef} className="pointer-events-none absolute inset-0 z-10">
      <div className="absolute inset-y-0 w-px bg-surface" style={{ left: `${positionPct}%` }} />
      {beforeLabel && (
        <div
          className="absolute top-16 -translate-x-full border border-border-strong bg-surface px-2 py-1 text-caption text-foreground"
          style={{ left: `calc(${positionPct}% - 8px)` }}
        >
          {beforeLabel}
        </div>
      )}
      {afterLabel && (
        <div
          className="absolute top-16 border border-border-strong bg-surface px-2 py-1 text-caption text-foreground"
          style={{ left: `calc(${positionPct}% + 8px)` }}
        >
          {afterLabel}
        </div>
      )}
      <button
        type="button"
        role="slider"
        aria-label="Before/After 비교 위치"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(positionPct)}
        className="pointer-events-auto absolute top-1/2 h-8 w-8 -translate-x-1/2 -translate-y-1/2 touch-none rounded-full border border-border-strong bg-surface"
        style={{ left: `${positionPct}%` }}
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={(event) => {
          if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
          updateFromClientX(event.clientX);
        }}
        onKeyDown={(event) => {
          if (event.key === 'ArrowLeft') {
            event.preventDefault();
            setPositionPct(positionPct - keyboardStepPct);
          } else if (event.key === 'ArrowRight') {
            event.preventDefault();
            setPositionPct(positionPct + keyboardStepPct);
          } else if (event.key === 'Home') {
            event.preventDefault();
            setPositionPct(0);
          } else if (event.key === 'End') {
            event.preventDefault();
            setPositionPct(100);
          }
        }}
      />
    </div>
  );
}
