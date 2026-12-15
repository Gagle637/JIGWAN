export const buildingPanelMinWidthPx = 440;
export const buildingPanelMaxWidthPx = 560;
export const buildingPanelMarginPx = 16;
export const buildingPanelWidthCss
  = `clamp(min(${buildingPanelMinWidthPx}px, calc(100vw - ${buildingPanelMarginPx * 2}px)), 30vw, ${buildingPanelMaxWidthPx}px)`;

export function getBuildingPanelWidthPx(): number {
  const minPx = Math.min(buildingPanelMinWidthPx, window.innerWidth - buildingPanelMarginPx * 2);
  const preferredPx = Math.min(window.innerWidth * 0.3, buildingPanelMaxWidthPx);
  return Math.max(minPx, preferredPx);
}

export function getPanPaddingWithPanel(): number[] {
  return [40, 40 + getBuildingPanelWidthPx(), 40, 40];
}

export const panMaxZoomDefault = 17;
