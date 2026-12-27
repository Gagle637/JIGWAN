import { useEffect, useRef } from 'react';
import type { NavigateFunction } from 'react-router-dom';
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom';

import { pushMobileLocationState, readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

interface UseMobileSearchHistoryParams {
  isOpen: boolean;
  setIsOpen: (value: boolean) => void;
  queryEligible: boolean;
}

// React Router location은 반영이 늦을 수 있어, 그 순간의 window.history.state.usr을 직접 읽어 판단한다.
function scheduleSearchFlagRemoval(navigate: NavigateFunction): void {
  window.setTimeout(() => {
    if (readMobileLocationState(window.history.state?.usr).mobileSearchOpen === true) {
      navigate(-1);
    }
  }, 0);
}

export function useMobileSearchHistory({ isOpen, setIsOpen, queryEligible }: UseMobileSearchHistoryParams): void {
  const isMobile = useIsMobile();
  const location = useLocation();
  const navigate = useNavigate();
  const navigationType = useNavigationType();
  const setOpenPanel = useFloatingPanelStore((state) => state.setOpenPanel);
  const isListVisible = isOpen && queryEligible;

  const lastLocationKeyRef = useRef<string | null>(null);
  const previousListVisibleRef = useRef(isListVisible);
  const isFreshNavigation = location.key !== lastLocationKeyRef.current;

  useEffect(() => {
    if (!isFreshNavigation) return;
    lastLocationKeyRef.current = location.key;
    if (!isMobile) return;

    const flagNow = readMobileLocationState(location.state).mobileSearchOpen === true;
    if (!flagNow) {
      if (isOpen) setIsOpen(false);
      return;
    }
    if (navigationType !== 'POP') {
      // 쌓은 직후 바로 닫혔으면(결과가 뜨자마자 닫음) 그대로 두지 않고 뺀다.
      if (!isListVisible) scheduleSearchFlagRemoval(navigate);
      return;
    }
    if (queryEligible) {
      setIsOpen(true);
    } else {
      const merged = { ...readMobileLocationState(location.state) };
      delete merged.mobileSearchOpen;
      navigate(location.pathname + location.search, { replace: true, state: merged });
    }
  }, [
    isFreshNavigation,
    location,
    navigationType,
    isMobile,
    isOpen,
    isListVisible,
    queryEligible,
    navigate,
    setIsOpen,
  ]);

  useEffect(() => {
    if (isFreshNavigation) return;
    if (!isMobile) return;
    if (!isListVisible) return;
    const current = readMobileLocationState(location.state);
    if (current.mobileSearchOpen === true) return;
    const otherPanelOpen = current.mobileFloating !== undefined;
    if (otherPanelOpen) setOpenPanel(null);
    pushMobileLocationState(
      navigate,
      location,
      { mobileSearchOpen: true, mobileFloating: undefined },
      { replace: otherPanelOpen },
    );
  }, [isFreshNavigation, isMobile, isListVisible, location, navigate, setOpenPanel]);

  // 패널이 열린 채 글자가 모자라 보여줄 결과가 없으면 "한 칸 쌓기"가 반응하지 않으므로, 여기서 직접 패널을 닫는다.
  useEffect(() => {
    if (isFreshNavigation) return;
    if (!isMobile) return;
    if (!isOpen || isListVisible) return;
    const current = readMobileLocationState(location.state);
    if (current.mobileFloating === undefined) return;
    navigate(-1);
  }, [isFreshNavigation, isMobile, isOpen, isListVisible, location, navigate]);

  useEffect(() => {
    const wasVisible = previousListVisibleRef.current;
    previousListVisibleRef.current = isListVisible;
    if (isFreshNavigation) return;
    if (!isMobile) return;
    if (!(wasVisible && !isListVisible)) return;
    const current = readMobileLocationState(location.state);
    if (current.mobileSearchOpen !== true) return;
    scheduleSearchFlagRemoval(navigate);
  }, [isFreshNavigation, isMobile, isListVisible, location, navigate]);
}
