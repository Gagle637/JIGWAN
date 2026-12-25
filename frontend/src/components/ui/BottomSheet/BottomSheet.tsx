import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { cn } from '@/lib/cn';

import { useSwipeGesture } from './useSwipeGesture';
import type { SwipeDirection } from './useSwipeGesture';

export type SheetSnapPoint = 'half' | 'full';

interface BottomSheetProps {
  snapPoint: SheetSnapPoint;
  onSnapPointChange: (point: SheetSnapPoint) => void;
  onClose: () => void;
  closeRequested?: boolean;
  onHeightChange?: (heightPx: number) => void;
  headerSlot: ReactNode;
  children: ReactNode;
}

const closeAnimationMs = 240;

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

function visibleHeightPx(point: SheetSnapPoint, viewportHeightPx: number): number {
  return point === 'half' ? viewportHeightPx * 0.5 : viewportHeightPx;
}

function stepOffsetPx(point: SheetSnapPoint, viewportHeightPx: number): number {
  return Math.max(0, viewportHeightPx - visibleHeightPx(point, viewportHeightPx));
}

export function BottomSheet({
  snapPoint,
  onSnapPointChange,
  onClose,
  closeRequested,
  onHeightChange,
  headerSlot,
  children,
}: BottomSheetProps) {
  const sheetRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<HTMLButtonElement>(null);
  const headerRef = useRef<HTMLDivElement>(null);
  const skipNextTransitionRef = useRef(false);
  const closeTimeoutRef = useRef<number | null>(null);
  const [isSlideClosing, setIsSlideClosing] = useState(false);
  const [viewportHeightPx, setViewportHeightPx] = useState(0);
  const [contentHeightPx, setContentHeightPx] = useState(0);
  const prefersReducedMotion = usePrefersReducedMotion();

  // 시트가 들어 있는 지도 영역 자체의 실제 높이를 잰다 — window.innerHeight나 시트 자신의
  // CSS 높이(h-dvh 등)는 주소창이 접히고 펴지는 타이밍에 이 영역의 실제 크기와 어긋날 수 있다.
  useLayoutEffect(() => {
    const container = sheetRef.current?.parentElement;
    if (!container) return undefined;
    setViewportHeightPx(container.getBoundingClientRect().height);
    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      setViewportHeightPx((prev) => {
        if (prev !== 0 && entry.contentRect.height !== prev) skipNextTransitionRef.current = true;
        return entry.contentRect.height;
      });
    });
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    skipNextTransitionRef.current = false;
  }, [viewportHeightPx]);

  useLayoutEffect(() => {
    const handleHeightPx = handleRef.current?.getBoundingClientRect().height ?? 0;
    const headerHeightPx = headerRef.current?.getBoundingClientRect().height ?? 0;
    setContentHeightPx(Math.max(0, visibleHeightPx(snapPoint, viewportHeightPx) - handleHeightPx - headerHeightPx));
  }, [snapPoint, viewportHeightPx]);

  useEffect(() => {
    onHeightChange?.(visibleHeightPx(snapPoint, viewportHeightPx));
  }, [snapPoint, viewportHeightPx, onHeightChange]);

  useEffect(() => () => {
    if (closeTimeoutRef.current !== null) window.clearTimeout(closeTimeoutRef.current);
  }, []);

  const startClosing = useCallback(() => {
    if (isSlideClosing) return;
    if (prefersReducedMotion) {
      onClose();
      return;
    }
    setIsSlideClosing(true);
    closeTimeoutRef.current = window.setTimeout(onClose, closeAnimationMs);
  }, [isSlideClosing, prefersReducedMotion, onClose]);

  useEffect(() => {
    if (closeRequested) startClosing();
  }, [closeRequested, startClosing]);

  function handleSwipe(direction: SwipeDirection) {
    if (direction === 'up') {
      if (snapPoint === 'half') onSnapPointChange('full');
      return;
    }
    if (snapPoint === 'full') onSnapPointChange('half');
    else startClosing();
  }

  useSwipeGesture(handleRef, {
    onSwipeStart: () => {
      if (isSlideClosing) return false;
    },
    onSwipe: handleSwipe,
  });

  useSwipeGesture(headerRef, {
    onSwipeStart: () => {
      if (isSlideClosing) return false;
    },
    onSwipe: handleSwipe,
  });

  useSwipeGesture(contentRef, {
    onSwipeStart: () => {
      if (isSlideClosing) return false;
      if (snapPoint !== 'full') return false;
      if ((contentRef.current?.scrollTop ?? 0) > 0) return false;
    },
    onSwipe: (direction) => {
      if (direction === 'down') onSnapPointChange('half');
    },
  });

  function handlePressHandle() {
    onSnapPointChange(snapPoint === 'half' ? 'full' : 'half');
  }

  const offsetPx = isSlideClosing ? viewportHeightPx : stepOffsetPx(snapPoint, viewportHeightPx);

  return (
    <div
      ref={sheetRef}
      className={cn(
        'absolute inset-x-0 bottom-0 z-30 flex h-full flex-col bg-surface',
        snapPoint !== 'full' && 'border-t border-border-strong',
        !prefersReducedMotion && !skipNextTransitionRef.current
        && 'transition-transform duration-[240ms] ease-out',
      )}
      style={{ transform: `translateY(${offsetPx}px)` }}
    >
      <button
        ref={handleRef}
        type="button"
        aria-label={`시트 높이: ${snapPoint === 'half' ? '절반' : '전체'}`}
        className="flex h-m-sheet-handle flex-none touch-none items-center justify-center"
        onClick={handlePressHandle}
      >
        <span className="h-1 w-9 rounded-sm bg-border-strong" aria-hidden="true" />
      </button>
      <div ref={headerRef} className="touch-none">{headerSlot}</div>
      <div
        ref={contentRef}
        className={cn(
          'flex flex-none touch-pan-y flex-col overflow-y-auto overscroll-contain px-5 pb-6',
          snapPoint === 'full' && 'pt-6',
        )}
        style={{ height: contentHeightPx }}
      >
        {children}
      </div>
    </div>
  );
}
