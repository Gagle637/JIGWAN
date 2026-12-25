import type { Location, NavigateFunction } from 'react-router-dom';

export interface MobileLocationState {
  mobileSheetFull?: true;
  mobileFloating?: 'layers' | 'favorites';
}

function isMobileFloatingValue(value: unknown): value is 'layers' | 'favorites' {
  return value === 'layers' || value === 'favorites';
}

export function readMobileLocationState(state: unknown): MobileLocationState {
  if (typeof state !== 'object' || state === null) return {};
  const result: MobileLocationState = {};
  if ('mobileSheetFull' in state && state.mobileSheetFull === true) {
    result.mobileSheetFull = true;
  }
  if ('mobileFloating' in state && isMobileFloatingValue(state.mobileFloating)) {
    result.mobileFloating = state.mobileFloating;
  }
  return result;
}

export function pushMobileLocationState(
  navigate: NavigateFunction,
  location: Location,
  patch: MobileLocationState,
  options?: { replace?: boolean },
) {
  navigate(location.pathname + location.search, {
    replace: options?.replace ?? false,
    state: { ...readMobileLocationState(location.state), ...patch },
  });
}
