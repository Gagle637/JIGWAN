import { useLocation } from 'react-router-dom';

import { readMobileLocationState } from '@/lib/mobileLocationState';
import type { MobileLocationState } from '@/lib/mobileLocationState';

import { useFloatingPanelStore } from './floatingPanelStore';

interface AbsorbOptions {
  forceReplace?: boolean;
}

interface AbsorbedNav {
  replace: boolean;
  state: MobileLocationState;
}

// 패널이 열린 채 기록을 바꾸는 동작은 전부 이 훅을 거쳐야 push가 패널 칸 위에 쌓이지 않는다.
export function useMobileFloatingPanelClose() {
  const location = useLocation();
  const setOpenPanel = useFloatingPanelStore((state) => state.setOpenPanel);
  const current = readMobileLocationState(location.state);
  const isPanelOpen = current.mobileFloating !== undefined;
  const isSearchOpen = current.mobileSearchOpen === true;

  function absorb(
    patch: Omit<MobileLocationState, 'mobileFloating' | 'mobileSearchOpen'> = {},
    options?: AbsorbOptions,
  ): AbsorbedNav {
    if (isPanelOpen) setOpenPanel(null);
    const merged: MobileLocationState = { ...current, ...patch };
    if (isPanelOpen) delete merged.mobileFloating;
    if (isSearchOpen) delete merged.mobileSearchOpen;
    return { replace: isPanelOpen || isSearchOpen || (options?.forceReplace ?? false), state: merged };
  }

  return { isPanelOpen, absorb };
}
