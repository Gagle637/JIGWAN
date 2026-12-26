import { useRef } from 'react';
import { faChevronLeft, faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { useLocation } from 'react-router-dom';

import { mobileTopInsetPx } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { mobileAttributionBottomOffset } from '@/features/map/mobileOverlayOffset';
import { cn } from '@/lib/cn';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import type { ChangeComparePeriod } from '@/types/insight';

const keyboardStepPct = 2;
const mobileTransition = 'motion-safe:transition-[top,bottom] motion-safe:duration-[240ms] motion-safe:ease-out';
const mobileTagBottomStyle = {
  bottom: `calc(${mobileAttributionBottomOffset} + var(--m-legend-height, 0px) + 16px)`,
};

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
  const isMobile = useIsMobile();
  const location = useLocation();
  const isOpen = useBeforeAfterSwipeStore((state) => state.isOpen);
  const comparePeriod = useBeforeAfterSwipeStore((state) => state.comparePeriod);
  const positionPct = useBeforeAfterSwipeStore((state) => state.positionPct);
  const setPositionPct = useBeforeAfterSwipeStore((state) => state.setPositionPct);
  const containerRef = useRef<HTMLDivElement>(null);
  const isSheetFull = readMobileLocationState(location.state).mobileSheetFull === true;

  if (!isOpen || !comparePeriod) return null;
  if (isMobile && isSheetFull) return null;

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
      <div
        className={cn('absolute w-px bg-surface', isMobile ? mobileTransition : 'inset-y-0')}
        style={{
          left: `${positionPct}%`,
          top: isMobile ? mobileTopInsetPx : undefined,
          bottom: isMobile ? 'var(--m-sheet-offset, 0px)' : undefined,
        }}
      />
      {!isMobile && beforeLabel && (
        <div
          className="absolute top-16 -translate-x-full border border-border-strong bg-surface px-2 py-1 text-caption text-foreground"
          style={{ left: `calc(${positionPct}% - 8px)` }}
        >
          {beforeLabel}
        </div>
      )}
      {!isMobile && afterLabel && (
        <div
          className="absolute top-16 border border-border-strong bg-surface px-2 py-1 text-caption text-foreground"
          style={{ left: `calc(${positionPct}% + 8px)` }}
        >
          {afterLabel}
        </div>
      )}
      {isMobile && beforeLabel && (
        <div
          className={cn(
            'absolute left-m-inset whitespace-nowrap border border-border-strong bg-surface px-2 py-1 text-caption text-foreground',
            mobileTransition,
          )}
          style={mobileTagBottomStyle}
        >
          이전 · {beforeLabel}
        </div>
      )}
      {isMobile && afterLabel && (
        <div
          className={cn(
            'absolute right-m-inset whitespace-nowrap border border-border-strong bg-surface px-2 py-1 text-caption text-foreground',
            mobileTransition,
          )}
          style={mobileTagBottomStyle}
        >
          이후 · {afterLabel}
        </div>
      )}
      <button
        type="button"
        role="slider"
        aria-label="Before/After 비교 위치"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(positionPct)}
        className={cn(
          'pointer-events-auto absolute -translate-x-1/2 -translate-y-1/2 touch-none rounded-full border border-border-strong bg-surface',
          isMobile ? cn('h-11 w-11', mobileTransition) : 'top-1/2 h-8 w-8',
        )}
        style={{
          left: `${positionPct}%`,
          top: isMobile ? `calc((100% - var(--m-sheet-offset, 0px) + ${mobileTopInsetPx}px) / 2)` : undefined,
        }}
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
      >
        <span className="flex items-center justify-center gap-0.5 text-foreground" aria-hidden="true">
          <FontAwesomeIcon icon={faChevronLeft} className="h-2.5 w-2.5" />
          <FontAwesomeIcon icon={faChevronRight} className="h-2.5 w-2.5" />
        </span>
      </button>
    </div>
  );
}
