// 값은 index.css @theme의 --color-map-*, --opacity-map-*, --map-tile-filter와 같아야 함
// (OL Fill·Stroke·Text는 캔버스 2D API라 var()를 못 읽어 값을 직접 들고 있음).
// crimeLayerOpacity는 없음: 실제 타일을 받아 확인한 결과 0.45를 곱하면 저등급 띠가 거의 안
// 보여 createOlLayer.ts의 wms 분기는 opacity 1을 그대로 쓴다.
export const mapTokens = {
  paper: '#f4efe6',
  radiusLine: '#2a2622',
  radiusHalo: '#fbf9f5',
  selected: '#2f4a5e',
  mine: '#2a2622',
  devZone: '#2e6b63',
  buildingOutline: '#8a7f70', // border-strong. 건물 많은 곳에서 border(#dcd4c6)·border-strong
  // 60% 투명과 비교해 가장 잘 구분돼 선택함(design/plans/D-3.md 참고).
  selectedFillOpacity: 0.28,
  devZoneFillOpacity: 0.12,
  devZoneHighlightFillOpacity: 0.5,
} as const;
