export const buildingPanelMinWidthPx = 440;
export const buildingPanelMaxWidthPx = 560;
export const buildingPanelWidthCss = `clamp(${buildingPanelMinWidthPx}px, 30vw, ${buildingPanelMaxWidthPx}px)`;

export function getBuildingPanelWidthPx(): number {
  return Math.min(Math.max(window.innerWidth * 0.3, buildingPanelMinWidthPx), buildingPanelMaxWidthPx);
}

export function getPanPaddingWithPanel(): number[] {
  return [40, 40 + getBuildingPanelWidthPx(), 40, 40];
}

export const panMaxZoomDefault = 17;
