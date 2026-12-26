import { useLayoutEffect, useRef, useState } from 'react';
import { faCheck, faChevronDown, faChevronLeft, faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { useLocation } from 'react-router-dom';

import { Menu } from '@/components/ui/Menu';
import type { MenuItemConfig } from '@/components/ui/Menu';
import { mobileTopInsetPx } from '@/features/building/panelLayout';
import { useBeforeAfterReferenceRegion } from '@/features/building/useBeforeAfterReferenceRegion';
import { layerSlugs } from '@/features/map/layerSlugs';
import { mobileAttributionBottomOffset } from '@/features/map/mobileOverlayOffset';
import { useLayersQuery } from '@/features/map/queries';
import { zoomControlReservedWidthPx } from '@/features/map/zoomControlLayout';
import { cn } from '@/lib/cn';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

const keyboardStepPct = 2;
const labelGapPx = 8;
const mobileTransition = 'motion-safe:transition-[top,bottom] motion-safe:duration-[240ms] motion-safe:ease-out';
const mobileTagBottomStyle = {
  bottom: `calc(${mobileAttributionBottomOffset} + var(--m-legend-height, 0px) + 16px)`,
};

const seasonLabels: Record<string, string> = { spring: '봄', summer: '여름', fall: '가을', winter: '겨울' };

function formatYearSeason(year: number, season: string): string {
  return `${year}년 ${seasonLabels[season] ?? season}`;
}

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

export function BeforeAfterSwipeControl() {
  const isMobile = useIsMobile();
  const location = useLocation();
  const { data: layerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isVisible = useLayerVisible(layerSlugs.beforeAfter, layerDef?.default_visible ?? false);
  const selectedYear = useBeforeAfterSwipeStore((state) => state.selectedYear);
  const setSelectedYear = useBeforeAfterSwipeStore((state) => state.setSelectedYear);
  const positionPct = useBeforeAfterSwipeStore((state) => state.positionPct);
  const setPositionPct = useBeforeAfterSwipeStore((state) => state.setPositionPct);
  const containerRef = useRef<HTMLDivElement>(null);
  const beforeLabelRef = useRef<HTMLButtonElement>(null);
  const afterLabelRef = useRef<HTMLDivElement>(null);
  const [menuAnchor, setMenuAnchor] = useState<{ x: number; y: number } | null>(null);
  const [labelBoxPx, setLabelBoxPx] = useState({ container: 0, before: 0, after: 0 });
  const isSheetFull = readMobileLocationState(location.state).mobileSheetFull === true;

  const regions = layerDef?.source_params.regions ?? [];
  const referenceRegion = useBeforeAfterReferenceRegion(regions);
  const compareOptions = referenceRegion?.compare ?? [];
  const ready = isVisible && positionPct !== null && selectedYear !== null && compareOptions.length > 0;

  const selectedCompare = compareOptions.find((item) => item.year === selectedYear);
  const beforeLabel = selectedCompare ? formatYearSeason(selectedCompare.year, selectedCompare.season) : null;
  const [afterYearStr, afterSeason] = (referenceRegion?.season ?? '').split('-');
  const afterLabel = afterYearStr ? formatYearSeason(Number(afterYearStr), afterSeason) : null;

  useLayoutEffect(() => {
    if (!ready || isMobile) return;
    const container = containerRef.current;
    if (!container) return;
    function measure() {
      setLabelBoxPx({
        container: container?.getBoundingClientRect().width ?? 0,
        before: beforeLabelRef.current?.offsetWidth ?? 0,
        after: afterLabelRef.current?.offsetWidth ?? 0,
      });
    }
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    return () => observer.disconnect();
  }, [ready, isMobile, beforeLabel, afterLabel, positionPct]);

  if (!ready) return null;
  if (isMobile && isSheetFull) return null;

  function updateFromClientX(clientX: number) {
    const container = containerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    setPositionPct(((clientX - rect.left) / rect.width) * 100);
  }

  function openYearMenu(labelRect: DOMRect) {
    setMenuAnchor(isMobile ? { x: labelRect.left, y: labelRect.top } : { x: labelRect.left, y: labelRect.bottom });
  }

  const menuItems: MenuItemConfig[] = compareOptions.map((item) => ({
    key: String(item.year),
    label: formatYearSeason(item.year, item.season),
    icon: item.year === selectedYear ? faCheck : undefined,
    onSelect: () => setSelectedYear(item.year),
  }));

  const rawLeftPx = (labelBoxPx.container * (positionPct ?? 0)) / 100;
  let beforeLeftPx = Math.max(labelBoxPx.before + labelGapPx, rawLeftPx - labelGapPx) - labelBoxPx.before;
  let afterLeftPx = Math.min(
    labelBoxPx.container - labelGapPx - labelBoxPx.after - zoomControlReservedWidthPx,
    rawLeftPx + labelGapPx,
  );
  // 경계선이 가장자리에 가까우면 두 라벨이 같은 쪽으로 밀려 겹친다 — 가장자리에 붙은 쪽은 두고 반대쪽만 밀어낸다.
  if (beforeLeftPx + labelBoxPx.before + labelGapPx > afterLeftPx) {
    const pinnedToLeftEdge = beforeLeftPx - labelGapPx;
    const pinnedToRightEdge = labelBoxPx.container - labelGapPx - (afterLeftPx + labelBoxPx.after);
    if (pinnedToLeftEdge <= pinnedToRightEdge) {
      afterLeftPx = beforeLeftPx + labelBoxPx.before + labelGapPx;
    } else {
      beforeLeftPx = afterLeftPx - labelBoxPx.before - labelGapPx;
    }
  }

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
        <button
          ref={beforeLabelRef}
          type="button"
          className="pointer-events-auto absolute top-16 flex items-center gap-1 whitespace-nowrap border border-border-strong bg-surface px-2 py-1 text-caption text-foreground"
          style={{ left: labelBoxPx.container > 0 ? beforeLeftPx : undefined }}
          onClick={(event) => openYearMenu(event.currentTarget.getBoundingClientRect())}
        >
          {beforeLabel}
          {compareOptions.length > 1 && <FontAwesomeIcon icon={faChevronDown} className="h-2.5 w-2.5" />}
        </button>
      )}
      {!isMobile && afterLabel && (
        <div
          ref={afterLabelRef}
          className="absolute top-16 whitespace-nowrap border border-border-strong bg-surface px-2 py-1 text-caption text-foreground"
          style={{ left: labelBoxPx.container > 0 ? afterLeftPx : undefined }}
        >
          {afterLabel}
        </div>
      )}
      {isMobile && beforeLabel && (
        <button
          type="button"
          className={cn(
            'pointer-events-auto absolute left-m-inset flex min-h-11 items-end whitespace-nowrap text-caption',
            mobileTransition,
          )}
          style={mobileTagBottomStyle}
          onClick={(event) => openYearMenu(event.currentTarget.getBoundingClientRect())}
        >
          <span className="flex items-center gap-1 border border-border-strong bg-surface px-2 py-1 text-caption text-foreground">
            이전 · {beforeLabel}
            {compareOptions.length > 1 && <FontAwesomeIcon icon={faChevronDown} className="h-2.5 w-2.5" />}
          </span>
        </button>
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
        aria-valuenow={Math.round(positionPct ?? 0)}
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
            setPositionPct((positionPct ?? 0) - keyboardStepPct);
          } else if (event.key === 'ArrowRight') {
            event.preventDefault();
            setPositionPct((positionPct ?? 0) + keyboardStepPct);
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
      <Menu
        open={menuAnchor !== null}
        anchor={menuAnchor}
        items={menuItems}
        placement={isMobile ? 'top' : 'bottom'}
        itemMinHeightPx={isMobile ? 44 : undefined}
        onClose={() => setMenuAnchor(null)}
      />
    </div>
  );
}
