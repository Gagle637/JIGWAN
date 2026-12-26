export interface MePageReturnState {
  from: string;
}

export function readMePageReturnState(state: unknown): string | undefined {
  if (typeof state !== 'object' || state === null) return undefined;
  if (!('from' in state) || typeof state.from !== 'string') return undefined;
  return state.from;
}
