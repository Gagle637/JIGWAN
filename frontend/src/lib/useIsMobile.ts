import { useSyncExternalStore } from 'react';

const mobileQuery = '(max-width: 767.98px)';

function subscribe(onChange: () => void) {
  const mediaQueryList = window.matchMedia(mobileQuery);
  mediaQueryList.addEventListener('change', onChange);
  return () => mediaQueryList.removeEventListener('change', onChange);
}

function getSnapshot(): boolean {
  return window.matchMedia(mobileQuery).matches;
}

export function useIsMobile(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot);
}
