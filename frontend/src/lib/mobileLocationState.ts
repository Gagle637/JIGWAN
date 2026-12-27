import type { Location, NavigateFunction } from 'react-router-dom';

export interface MobileLocationState {
  mobileSheetFull?: true;
  mobileFloating?: 'layers' | 'favorites';
  mobileSearchOpen?: true;
}

function isMobileFloatingValue(value: unknown): value is 'layers' | 'favorites' {
  return value === 'layers' || value === 'favorites';
}

const mobileLocationStateKeys: (keyof MobileLocationState)[] = [
  'mobileSheetFull',
  'mobileFloating',
  'mobileSearchOpen',
];

export function readMobileLocationState(state: unknown): MobileLocationState {
  if (typeof state !== 'object' || state === null) return {};
  const result: MobileLocationState = {};
  if ('mobileSheetFull' in state && state.mobileSheetFull === true) {
    result.mobileSheetFull = true;
  }
  if ('mobileFloating' in state && isMobileFloatingValue(state.mobileFloating)) {
    result.mobileFloating = state.mobileFloating;
  }
  if ('mobileSearchOpen' in state && state.mobileSearchOpen === true) {
    result.mobileSearchOpen = true;
  }
  return result;
}

export function pushMobileLocationState(
  navigate: NavigateFunction,
  location: Location,
  patch: MobileLocationState,
  options?: { replace?: boolean },
) {
  const merged: MobileLocationState = { ...readMobileLocationState(location.state), ...patch };
  for (const key of mobileLocationStateKeys) {
    if (key in patch && patch[key] === undefined) delete merged[key];
  }
  navigate(location.pathname + location.search, {
    replace: options?.replace ?? false,
    state: merged,
  });
}
