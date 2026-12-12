import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useIsFetching, useIsMutating } from '@tanstack/react-query';

import { InkLoader } from './InkLoader';

const showDelayMs = 300;
const minVisibleMs = 400;

function useDelayedVisible(isActive: boolean, delayMs: number, minVisibleMs: number): boolean {
  const [isVisible, setIsVisible] = useState(false);
  const isVisibleRef = useRef(false);
  const shownAtRef = useRef(0);

  useEffect(() => {
    isVisibleRef.current = isVisible;
  }, [isVisible]);

  useEffect(() => {
    if (isActive) {
      const showTimer = window.setTimeout(() => {
        shownAtRef.current = Date.now();
        setIsVisible(true);
      }, delayMs);
      return () => window.clearTimeout(showTimer);
    }

    if (!isVisibleRef.current) return;
    const remaining = Math.max(0, minVisibleMs - (Date.now() - shownAtRef.current));
    const hideTimer = window.setTimeout(() => setIsVisible(false), remaining);
    return () => window.clearTimeout(hideTimer);
  }, [isActive, delayMs, minVisibleMs]);

  return isVisible;
}

export function LoadingOverlay() {
  const blockingMutationCount = useIsMutating({ predicate: (mutation) => mutation.options.meta?.blocking === true });
  const blockingQueryCount = useIsFetching({ predicate: (query) => query.meta?.blocking === true });
  const isActive = blockingMutationCount + blockingQueryCount > 0;
  const isVisible = useDelayedVisible(isActive, showDelayMs, minVisibleMs);

  useEffect(() => {
    if (!isVisible) return;
    const root = document.getElementById('root');
    const previouslyFocused = document.activeElement;
    root?.setAttribute('inert', '');
    return () => {
      root?.removeAttribute('inert');
      if (previouslyFocused instanceof HTMLElement && document.contains(previouslyFocused)) {
        previouslyFocused.focus();
      }
    };
  }, [isVisible]);

  if (!isVisible) return null;

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/85">
      <InkLoader className="mx-auto" />
    </div>,
    document.body,
  );
}
