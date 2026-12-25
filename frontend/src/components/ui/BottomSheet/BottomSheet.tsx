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
  // 열려 있는 채로 안의 내용(건물 등)만 바뀔 때 이 값을 바꿔 넣으면, remount 없이 닫기
  // 진행 상태·스크롤만 리셋한다(진입 애니메이션은 다시 재생되지 않음).
  contentKey?: string | number;
  onHeightChange?: (heightPx: number, snapPoint: SheetSnapPoint) => void;
  onVisibleHeightChange?: (heightPx: number) => void;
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
  contentKey,
  onHeightChange,
  onVisibleHeightChange,
  headerSlot,
  children,
}: BottomSheetProps) {
  const sheetRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<HTMLButtonElement>(null);
  const headerRef = useRef<HTMLDivElement>(null);
  const skipNextTransitionRef = useRef(false);
  const closeTimeoutRef = useRef<number | null>(null);
  const frameRef = useRef(0);
  const [isSlideClosing, setIsSlideClosing] = useState(false);
  const [viewportHeightPx, setViewportHeightPx] = useState(0);
  const [contentHeightPx, setContentHeightPx] = useState(0);
  const prefersReducedMotion = usePrefersReducedMotion();
  // viewportHeightPx 측정 전(0)을 목표 위치 계산에 쓰면 위에서 절반으로 내려오는 것처럼 보인다.
  const [hasEntered, setHasEntered] = useState(prefersReducedMotion);

  // window.innerHeight 대신 컨테이너 자체를 재는 이유: 주소창이 접히고 펴지는 타이밍에 둘이
  // 어긋날 수 있다.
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
    // 0은 아직 측정 전이라는 뜻 — 이 값을 상위(지도 padding 등)로 보내면 거짓 변화로 두 번
    // 반응한다.
    if (viewportHeightPx === 0) return;
    onHeightChange?.(visibleHeightPx(snapPoint, viewportHeightPx), snapPoint);
  }, [snapPoint, viewportHeightPx, onHeightChange]);

  // 닫는 도중(또는 닫힌 뒤) 다른 내용으로 바뀌면 그 진행 상태·스크롤만 리셋한다(hasEntered는
  // 안 건드려 진입 애니메이션이 다시 재생되지 않음).
  useEffect(() => {
    if (closeTimeoutRef.current !== null) {
      window.clearTimeout(closeTimeoutRef.current);
      closeTimeoutRef.current = null;
    }
    setIsSlideClosing(false);
    if (contentRef.current) contentRef.current.scrollTop = 0;
  }, [contentKey]);

  useEffect(() => {
    if (hasEntered) return;
    // rAF 한 번으론 다음 페인트 전이라, 닫힌 위치가 실제로 그려지기 전에 절반으로 또 바뀔 수
    // 있다 — 두 번째 rAF(첫 rAF 이후의 다음 페인트 뒤)에서 바꿔야 한다.
    const outerFrame = requestAnimationFrame(() => {
      const innerFrame = requestAnimationFrame(() => setHasEntered(true));
      frameRef.current = innerFrame;
    });
    frameRef.current = outerFrame;
    return () => cancelAnimationFrame(frameRef.current);
  }, [hasEntered]);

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

  const offsetPx = isSlideClosing || !hasEntered ? viewportHeightPx : stepOffsetPx(snapPoint, viewportHeightPx);

  // 패딩용 onHeightChange와 달리 닫히는 동안에도 0으로 돌아가야 지도 출처 표기가 같이
  // 내려가 닫힌 뒤 화면에 안 남는다.
  const visibleOffsetPx = viewportHeightPx - offsetPx;

  useEffect(() => {
    onVisibleHeightChange?.(visibleOffsetPx);
    return () => onVisibleHeightChange?.(0);
  }, [visibleOffsetPx, onVisibleHeightChange]);

  return (
    <div
      ref={sheetRef}
      className={cn(
        'absolute inset-x-0 bottom-0 z-30 flex h-full flex-col bg-surface',
        snapPoint !== 'full' && 'border-t border-border-strong',
        // hasEntered 전에 트랜지션 클래스를 켜면 뷰포트 측정 layout effect의 리플로가 아직
        // 안 그려진 중간값(0)을 트랜지션 시작점으로 눌러 버린다.
        !prefersReducedMotion && !skipNextTransitionRef.current && hasEntered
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
