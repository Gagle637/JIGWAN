export const buildingPanelMinWidthPx = 440;
export const buildingPanelMaxWidthPx = 560;
export const buildingPanelMarginPx = 16;
export const buildingPanelWidthCss
  = `clamp(min(${buildingPanelMinWidthPx}px, calc(100vw - ${buildingPanelMarginPx * 2}px)), 30vw, ${buildingPanelMaxWidthPx}px)`;

export const buildingPanelExpandedMaxWidthPx = 800;
export const buildingPanelExpandedWidthCss
  = `min(${buildingPanelExpandedMaxWidthPx}px, calc(100vw - ${buildingPanelMarginPx * 2}px))`;

export function getBuildingPanelWidthPx(expanded = false): number {
  const marginPx = buildingPanelMarginPx * 2;
  if (expanded) {
    return Math.min(buildingPanelExpandedMaxWidthPx, window.innerWidth - marginPx);
  }
  const minPx = Math.min(buildingPanelMinWidthPx, window.innerWidth - marginPx);
  const preferredPx = Math.min(window.innerWidth * 0.3, buildingPanelMaxWidthPx);
  return Math.max(minPx, preferredPx);
}

export function getPanPaddingWithPanel(): number[] {
  return [40, 40 + getBuildingPanelWidthPx(), 40, 40];
}

export const panMaxZoomDefault = 17;

// 1단계: 칩 줄이 없어 검색창(m-inset 12 + control-height 48 + m-inset 12)만 더한다.
// 2단계에서 칩 줄 높이를 더한다.
export const mobileTopInsetPx = 72;
const mobileSideInsetPx = 16;

export function getMobilePanPadding(sheetHeightPx: number, topInsetPx: number): number[] {
  return [topInsetPx, mobileSideInsetPx, sheetHeightPx + mobileSideInsetPx, mobileSideInsetPx];
}
