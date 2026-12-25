import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { cn } from '@/lib/cn';

import { useSheetDrag } from './useSheetDrag';

export type SheetSnapPoint = 'peek' | 'half' | 'full';

interface BottomSheetProps {
  snapPoint: SheetSnapPoint;
  onSnapPointChange: (point: SheetSnapPoint) => void;
  onClose: () => void;
  onHeightChange?: (heightPx: number) => void;
  headerSlot?: ReactNode;
  children: ReactNode;
}

const snapOrder: SheetSnapPoint[] = ['peek', 'half', 'full'];
const snapLabel: Record<SheetSnapPoint, string> = { peek: '살짝 보임', half: '절반', full: '전체' };
const peekCloseThresholdPx = 112;
const velocityThresholdPxPerMs = 0.5;
const settleFractionThreshold = 0.25;

function usePrefersReducedMotion(): boolean {
  const [prefers, setPrefers] = useState(
    () => window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  );
  useEffect(() => {
    const mediaQueryList = window.matchMedia('(prefers-reduced-motion: reduce)');
    const handleChange = () => setPrefers(mediaQueryList.matches);
    mediaQueryList.addEventListener('change', handleChange);
    return () => mediaQueryList.removeEventListener('change', handleChange);
  }, []);
  return prefers;
}

export function BottomSheet({
  snapPoint,
  onSnapPointChange,
  onClose,
  onHeightChange,
  headerSlot,
  children,
}: BottomSheetProps) {
  const sheetRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<HTMLButtonElement>(null);
  const [dragOffsetPx, setDragOffsetPx] = useState(0);
  const [isDragging, setIsDragging] = useState(false);
  const prefersReducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    if (!sheetRef.current || !onHeightChange) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) onHeightChange(entry.contentRect.height);
    });
    observer.observe(sheetRef.current);
    return () => observer.disconnect();
  }, [onHeightChange]);

  function settle(deltaY: number, velocityPxPerMs: number) {
    setIsDragging(false);
    setDragOffsetPx(0);
    const currentIndex = snapOrder.indexOf(snapPoint);
    const movingDown = deltaY > 0;

    if (snapPoint === 'peek' && movingDown
      && (deltaY > peekCloseThresholdPx || velocityPxPerMs > velocityThresholdPxPerMs)) {
      onClose();
      return;
    }

    const sheetHeightPx = sheetRef.current?.getBoundingClientRect().height ?? 0;
    const crossesByVelocity = Math.abs(velocityPxPerMs) > velocityThresholdPxPerMs;
    const crossesByDistance = sheetHeightPx > 0 && Math.abs(deltaY) > sheetHeightPx * settleFractionThreshold;
    if (!crossesByVelocity && !crossesByDistance) return;

    const nextIndex = movingDown ? currentIndex - 1 : currentIndex + 1;
    if (nextIndex < 0) {
      onClose();
      return;
    }
    const clampedIndex = Math.min(snapOrder.length - 1, Math.max(0, nextIndex));
    if (snapOrder[clampedIndex] !== snapPoint) onSnapPointChange(snapOrder[clampedIndex]);
  }

  useSheetDrag(handleRef, {
    onDragMove: (deltaY) => {
      setIsDragging(true);
      setDragOffsetPx(deltaY);
    },
    onDragEnd: settle,
  });

  useSheetDrag(sheetRef, {
    onDragStart: () => {
      if (snapPoint === 'full' && (contentRef.current?.scrollTop ?? 0) > 0) return false;
    },
    onDragMove: (deltaY) => {
      setIsDragging(true);
      setDragOffsetPx(deltaY);
    },
    onDragEnd: settle,
  });

  function handlePressHandle() {
    // README: "peek → 절반 → 전체 → 절반" — peek·절반에서는 다음 단계로, 전체에서는 절반으로
    // (순환이 아니다. 전체에서 눌러도 peek로 가지 않는다).
    if (snapPoint === 'peek') onSnapPointChange('half');
    else if (snapPoint === 'half') onSnapPointChange('full');
    else onSnapPointChange('half');
  }

  return (
    <div
      ref={sheetRef}
      className={cn(
        'absolute inset-x-0 bottom-0 z-30 flex flex-col bg-surface',
        snapPoint === 'peek' && 'h-m-sheet-peek',
        snapPoint === 'half' && 'h-m-sheet-half',
        snapPoint === 'full' && 'h-m-sheet-full',
        snapPoint !== 'full' && 'border-t border-border-strong',
        !isDragging && !prefersReducedMotion && 'transition-[height] duration-[240ms] ease-out',
      )}
      style={{
        transform: dragOffsetPx ? `translateY(${dragOffsetPx}px)` : undefined,
      }}
    >
      <button
        ref={handleRef}
        type="button"
        aria-label={`시트 높이: ${snapLabel[snapPoint]}`}
        className="flex h-m-sheet-handle flex-none touch-none items-center justify-center"
        onClick={handlePressHandle}
      >
        <span className="h-1 w-9 rounded-sm bg-border-strong" aria-hidden="true" />
      </button>
      {headerSlot}
      <div
        ref={contentRef}
        className={cn(
          'flex min-h-0 flex-1 flex-col px-5 pb-6',
          snapPoint === 'full' ? 'overflow-y-auto pt-6' : 'overflow-hidden',
        )}
      >
        {children}
      </div>
    </div>
  );
}
