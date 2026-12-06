const initialDelayMs = 2000;
const backoffFactor = 1.5;
const maxDelayMs = 10000;

export function nextPollDelayMs(fetchCount: number): number {
  return Math.min(initialDelayMs * backoffFactor ** Math.max(fetchCount - 1, 0), maxDelayMs);
}
