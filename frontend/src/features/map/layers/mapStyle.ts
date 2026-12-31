import Fill from 'ol/style/Fill';
import Stroke from 'ol/style/Stroke';
import Style from 'ol/style/Style';

import { mapTokens } from './mapTokens';

export function withAlpha(hexColor: string, alpha: number): string {
  const r = parseInt(hexColor.slice(1, 3), 16);
  const g = parseInt(hexColor.slice(3, 5), 16);
  const b = parseInt(hexColor.slice(5, 7), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function createHatchPattern(color: string): CanvasPattern | null {
  const size = 6;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  for (const offset of [-size, 0, size]) {
    ctx.beginPath();
    ctx.moveTo(offset, size);
    ctx.lineTo(offset + size, 0);
    ctx.stroke();
  }
  return ctx.createPattern(canvas, 'repeat');
}

// 45도 빗금 패턴은 모듈 로드 시 한 번만 만들어 재사용한다.
const devZoneHatchPattern = createHatchPattern(mapTokens.devZone);

export const buildingStyle = new Style({
  stroke: new Stroke({ color: mapTokens.buildingOutline, width: 1 }),
  fill: new Fill({ color: 'rgba(0, 0, 0, 0.01)' }), // 클릭 판정용, 디자인 토큰과 무관
});

export const radiusStyle = [
  new Style({ stroke: new Stroke({ color: mapTokens.radiusHalo, width: 4 }) }),
  new Style({ stroke: new Stroke({ color: mapTokens.radiusLine, width: 2, lineDash: [6, 5] }) }),
];

export const buildingHighlightStyle = [
  new Style({ stroke: new Stroke({ color: mapTokens.radiusHalo, width: 6 }) }),
  new Style({
    stroke: new Stroke({ color: mapTokens.selected, width: 2.5 }),
    fill: new Fill({ color: withAlpha(mapTokens.selected, mapTokens.selectedFillOpacity) }),
  }),
];

export const changeAreaStyle = [
  new Style({ fill: new Fill({ color: withAlpha(mapTokens.devZone, mapTokens.devZoneFillOpacity) }) }),
  new Style({
    stroke: new Stroke({ color: mapTokens.devZone, width: 1.5 }),
    fill: devZoneHatchPattern ? new Fill({ color: devZoneHatchPattern }) : undefined,
  }),
];

export const changeAreaCompareStyle = [
  new Style({ stroke: new Stroke({ color: mapTokens.radiusHalo, width: 4 }) }),
  new Style({ stroke: new Stroke({ color: mapTokens.devZone, width: 2 }) }),
];

export const buildingHighlightCompareStyle = [
  new Style({ stroke: new Stroke({ color: mapTokens.radiusHalo, width: 6 }) }),
  new Style({ stroke: new Stroke({ color: mapTokens.selected, width: 2.5 }) }),
];

export const changeAreaSelectedStyle = new Style({
  stroke: new Stroke({ color: mapTokens.devZone, width: 3 }),
});

export const changeAreaHoverStyle = new Style({
  stroke: new Stroke({ color: mapTokens.devZone, width: 3 }),
  fill: new Fill({ color: withAlpha(mapTokens.devZone, mapTokens.devZoneHighlightFillOpacity) }),
});
