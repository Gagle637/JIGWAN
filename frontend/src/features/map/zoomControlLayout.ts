export const zoomControlReservedWidthPx = 48;

const collapsedPanelBorderPx = 2;
const collapsedPanelGapPx = 8;

export const zoomControlCollapsedPanelTopCss
  = `calc(var(--spacing-panel-inset) + var(--height-panel-bar) + ${collapsedPanelBorderPx + collapsedPanelGapPx}px)`;
