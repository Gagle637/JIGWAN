import type { Polygon } from 'geojson';
import type OlMap from 'ol/Map';

import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import {
  compareLabelBottomGapPx,
  legendBottomGapPx,
  mobileAttributionGapEm,
} from '@/features/map/mobileOverlayOffset';

type PanMode = 'reveal' | 'center';

interface PanMapToGeometryOptions {
  padding: number[];
  mode: PanMode;
}

const mobileOverlayTopClearancePx = 12;

function emToPx(el: HTMLElement, em: number): number {
  return parseFloat(getComputedStyle(el).fontSize) * em;
}

// 출처 글자(.ol-attribution ul)의 line-height는 index.css의 --text-notice-sm--line-height(15px)로
// px 고정값이라 보통 바로 읽힌다. 혹시 'normal'처럼 px로 못 읽으면 같은 폰트의 숨은 복제 줄로 실측한다.
function attributionLineHeightPx(attributionEl: HTMLElement): number {
  const lineHeightEl = attributionEl.querySelector('ul') ?? attributionEl;
  const computedLineHeight = getComputedStyle(lineHeightEl).lineHeight;
  const parsedPx = parseFloat(computedLineHeight);
  if (computedLineHeight.endsWith('px') && !Number.isNaN(parsedPx)) return parsedPx;

  const probe = lineHeightEl.cloneNode(false);
  if (!(probe instanceof HTMLElement)) return 0;
  probe.textContent = '\u00A0';
  probe.style.position = 'absolute';
  probe.style.visibility = 'hidden';
  attributionEl.appendChild(probe);
  const measuredPx = probe.getBoundingClientRect().height;
  attributionEl.removeChild(probe);
  return measuredPx;
}

// 세 요소의 위치(top/bottom)는 240ms transition이 걸려 있어 선택 직후엔 믿을 수 없으니 높이만 쓴다.
function topmostMobileOverlayTopFromSheetTopPx(map: OlMap, sheetHeightPx: number): number | null {
  const container = map.getTargetElement()?.parentElement;
  const attributionEl = container?.querySelector('.ol-attribution');
  if (!container || !(attributionEl instanceof HTMLElement)) return null;
  // 건물을 고른 직후 위성 레이어가 몇 초 뒤에 붙으면서 출처 글자가 한 줄 더 늘어날 수 있어 미리 비워 둔다.
  const attributionHeightPx = attributionEl.getBoundingClientRect().height + attributionLineHeightPx(attributionEl);

  const legendEl = container.querySelector('[data-mobile-map-overlay="crime-legend"]');
  const legendHeightPx = legendEl instanceof HTMLElement ? legendEl.getBoundingClientRect().height : 0;

  const labelEls = Array.from(container.querySelectorAll('[data-mobile-map-overlay="compare-label"]'))
    .filter((el): el is HTMLElement => el instanceof HTMLElement);

  // 0.5em은 그 식이 실제로 적용되는 요소 자신의 font-size로 풀린다(라벨은 text-xs라 attribution과 다름).
  // 라벨이 범례 위에 쌓일 때는 BeforeAfterSwipeControl.tsx의 calc처럼 범례 높이만 더하고 legendBottomGapPx는 더하지 않는다.
  if (labelEls.length > 0) {
    const topLabelEl = labelEls.reduce((tallest, el) => (
      el.getBoundingClientRect().height > tallest.getBoundingClientRect().height ? el : tallest
    ));
    return (
      sheetHeightPx + emToPx(topLabelEl, mobileAttributionGapEm) + attributionHeightPx + legendHeightPx
      + compareLabelBottomGapPx + topLabelEl.getBoundingClientRect().height
    );
  }

  if (legendEl instanceof HTMLElement) {
    return sheetHeightPx + emToPx(legendEl, mobileAttributionGapEm) + attributionHeightPx + legendBottomGapPx + legendHeightPx;
  }

  return sheetHeightPx + emToPx(attributionEl, mobileAttributionGapEm) + attributionHeightPx;
}

function axisShift(geomMin: number, geomMax: number, safeMin: number, safeMax: number, forceCenter: boolean): number {
  if (forceCenter || geomMax - geomMin > safeMax - safeMin) {
    return (safeMin + safeMax) / 2 - (geomMin + geomMax) / 2;
  }
  if (geomMin < safeMin) return safeMin - geomMin;
  if (geomMax > safeMax) return safeMax - geomMax;
  return 0;
}

export function getMobileRevealBottomPaddingPx(map: OlMap, minBottomPaddingPx: number, sheetHeightPx: number): number {
  const topFromBottomPx = topmostMobileOverlayTopFromSheetTopPx(map, sheetHeightPx);
  if (topFromBottomPx === null) return minBottomPaddingPx;
  const overlayBottomPaddingPx = topFromBottomPx + mobileOverlayTopClearancePx;
  return Math.max(minBottomPaddingPx, overlayBottomPaddingPx);
}

export function panMapToGeometry(map: OlMap, geometryGeoJson: Polygon, options: PanMapToGeometryOptions): void {
  const geometry = geoJsonFormat.readGeometry(geometryGeoJson, {
    dataProjection: 'EPSG:4326',
    featureProjection: 'EPSG:3857',
  });
  if (!geometry) return;
  const size = map.getSize();
  if (!size) return;

  const [top, right, bottom, left] = options.padding;
  const extent = geometry.getExtent();
  const topLeftPx = map.getPixelFromCoordinate([extent[0], extent[3]]);
  const bottomRightPx = map.getPixelFromCoordinate([extent[2], extent[1]]);
  if (!topLeftPx || !bottomRightPx) return;

  const forceCenter = options.mode === 'center';
  const shiftX = axisShift(topLeftPx[0], bottomRightPx[0], left, size[0] - right, forceCenter);
  const shiftY = axisShift(topLeftPx[1], bottomRightPx[1], top, size[1] - bottom, forceCenter);
  if (shiftX === 0 && shiftY === 0) return;

  const viewCenterPx: [number, number] = [size[0] / 2, size[1] / 2];
  const newCenter = map.getCoordinateFromPixel([viewCenterPx[0] - shiftX, viewCenterPx[1] - shiftY]);
  if (!newCenter) return;

  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  map.getView().animate({ center: newCenter, duration: prefersReducedMotion ? 0 : 300 });
}
