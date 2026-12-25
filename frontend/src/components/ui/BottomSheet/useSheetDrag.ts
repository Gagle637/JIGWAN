import { useEffect, useRef } from 'react';
import type { RefObject } from 'react';

const dragEngageThresholdPx = 8;

interface SheetDragCallbacks {
  onDragStart?: () => boolean | void;
  onDragMove: (deltaY: number) => void;
  onDragEnd: (deltaY: number, velocityPxPerMs: number) => void;
}

export function useSheetDrag(
  targetRef: RefObject<HTMLElement | null>,
  callbacks: SheetDragCallbacks,
) {
  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;

  useEffect(() => {
    const node = targetRef.current;
    if (!node) return;

    let startY = 0;
    let lastY = 0;
    let lastTime = 0;
    let dragging = false;
    let pointerId: number | null = null;

    const handlePointerDown = (event: PointerEvent) => {
      if (callbacksRef.current.onDragStart?.() === false) return;
      startY = event.clientY;
      lastY = event.clientY;
      lastTime = performance.now();
      dragging = false;
      pointerId = event.pointerId;
    };

    const handlePointerMove = (event: PointerEvent) => {
      if (pointerId === null || event.pointerId !== pointerId) return;
      const deltaY = event.clientY - startY;
      if (!dragging && Math.abs(deltaY) < dragEngageThresholdPx) return;
      if (!dragging) {
        dragging = true;
        node.setPointerCapture(pointerId);
      }
      lastY = event.clientY;
      lastTime = performance.now();
      callbacksRef.current.onDragMove(deltaY);
    };

    const handlePointerUp = (event: PointerEvent) => {
      if (pointerId === null || event.pointerId !== pointerId) return;
      if (dragging) {
        const deltaY = event.clientY - startY;
        const elapsedMs = Math.max(1, performance.now() - lastTime);
        const velocity = (event.clientY - lastY) / elapsedMs;
        callbacksRef.current.onDragEnd(deltaY, velocity);
      }
      dragging = false;
      pointerId = null;
    };

    node.addEventListener('pointerdown', handlePointerDown);
    node.addEventListener('pointermove', handlePointerMove);
    node.addEventListener('pointerup', handlePointerUp);
    node.addEventListener('pointercancel', handlePointerUp);
    return () => {
      node.removeEventListener('pointerdown', handlePointerDown);
      node.removeEventListener('pointermove', handlePointerMove);
      node.removeEventListener('pointerup', handlePointerUp);
      node.removeEventListener('pointercancel', handlePointerUp);
    };
  }, [targetRef]);
}
