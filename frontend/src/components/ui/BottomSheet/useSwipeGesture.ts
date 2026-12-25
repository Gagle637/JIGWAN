import { useEffect, useRef } from 'react';
import type { RefObject } from 'react';

const swipeDistanceThresholdPx = 24;
const swipeVelocityThresholdPxPerMs = 0.5;
const swipeVelocityEngageDistancePx = 8;

export type SwipeDirection = 'up' | 'down';

interface SwipeGestureCallbacks {
  onSwipeStart?: () => boolean | void;
  onSwipe: (direction: SwipeDirection) => void;
}

export function useSwipeGesture(
  targetRef: RefObject<HTMLElement | null>,
  callbacks: SwipeGestureCallbacks,
) {
  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;

  useEffect(() => {
    const node = targetRef.current;
    if (!node) return;

    let startX = 0;
    let startY = 0;
    let lastX = 0;
    let lastY = 0;
    let startTime = 0;
    let lastTime = 0;
    let active = false;
    let pointerId: number | null = null;

    const handlePointerDown = (event: PointerEvent) => {
      // 쓸기 영역 안의 버튼·링크(✕, 반경 탭 등)에서 시작한 누르기는 쓸기로 잡지 않는다 —
      // 포인터를 붙잡으면 그 클릭이 이 엘리먼트로 다시 타깃팅돼 사라진다. 쓸기 대상 자신이
      // 버튼(손잡이)인 경우는 뺀다.
      const interactiveAncestor = event.target instanceof Element ? event.target.closest('button, a') : null;
      if (interactiveAncestor && interactiveAncestor !== node) return;
      if (callbacksRef.current.onSwipeStart?.() === false) return;
      startX = event.clientX;
      startY = event.clientY;
      lastX = event.clientX;
      lastY = event.clientY;
      startTime = performance.now();
      lastTime = startTime;
      active = true;
      pointerId = event.pointerId;
      node.setPointerCapture(pointerId);
    };

    const handlePointerMove = (event: PointerEvent) => {
      if (!active || pointerId === null || event.pointerId !== pointerId) return;
      lastX = event.clientX;
      lastY = event.clientY;
      lastTime = performance.now();
    };

    function finish() {
      if (!active) return;
      active = false;
      pointerId = null;
      const deltaX = lastX - startX;
      const deltaY = lastY - startY;
      const elapsedMs = Math.max(1, lastTime - startTime);
      const velocityPxPerMs = Math.abs(deltaY) / elapsedMs;
      if (Math.abs(deltaX) > Math.abs(deltaY)) return;
      // 속도 판정은 세로로 8px 넘게 움직였을 때만 쓴다 — 누르기의 미세한 떨림(1~2px)을
      // 짧은 시간 안에 움직였다는 이유로 쓸기로 잘못 판정하지 않기 위해서다.
      const isLongEnough = Math.abs(deltaY) >= swipeDistanceThresholdPx;
      const isFastEnough
        = Math.abs(deltaY) >= swipeVelocityEngageDistancePx && velocityPxPerMs >= swipeVelocityThresholdPxPerMs;
      if (!isLongEnough && !isFastEnough) return;
      callbacksRef.current.onSwipe(deltaY < 0 ? 'up' : 'down');
    }

    const handlePointerUp = (event: PointerEvent) => {
      if (pointerId === null || event.pointerId !== pointerId) return;
      finish();
    };

    // pointercancel·lostpointercapture는 브라우저가 세로 스크롤을 가져가는 등 포인터가
    // 끊겨서 오는 이벤트라 event 좌표를 믿을 수 없다 — 취소로 버리지 않고 그때까지 움직인
    // 마지막 위치로 판정을 마무리한다.
    const handleInterrupted = (event: PointerEvent) => {
      if (pointerId === null || event.pointerId !== pointerId) return;
      finish();
    };

    node.addEventListener('pointerdown', handlePointerDown);
    node.addEventListener('pointermove', handlePointerMove);
    node.addEventListener('pointerup', handlePointerUp);
    node.addEventListener('pointercancel', handleInterrupted);
    node.addEventListener('lostpointercapture', handleInterrupted);
    return () => {
      node.removeEventListener('pointerdown', handlePointerDown);
      node.removeEventListener('pointermove', handlePointerMove);
      node.removeEventListener('pointerup', handlePointerUp);
      node.removeEventListener('pointercancel', handleInterrupted);
      node.removeEventListener('lostpointercapture', handleInterrupted);
    };
  }, [targetRef]);
}
