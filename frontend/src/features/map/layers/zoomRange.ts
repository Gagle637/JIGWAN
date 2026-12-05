const minZoomEpsilon = 0.0001;

export function toOlMinZoom(visibleFromZoom: number | null): number | undefined {
  if (visibleFromZoom === null) return undefined;
  return visibleFromZoom - minZoomEpsilon;
}

export function isAboveMinZoom(currentZoom: number, visibleFromZoom: number | null): boolean {
  const olMinZoom = toOlMinZoom(visibleFromZoom);
  if (olMinZoom === undefined) return true;
  return currentZoom > olMinZoom;
}

// OpenLayers의 minZoom은 경계값을 제외(초과부터 표시)하고 maxZoom은 포함(이하까지 표시)한다 —
// 비대칭이라 minZoom만 보정하고 maxZoom은 백엔드 값을 그대로 쓴다.
export function isBelowMaxZoom(currentZoom: number, maxZoom: number | null): boolean {
  if (maxZoom === null) return true;
  return currentZoom <= maxZoom;
}
