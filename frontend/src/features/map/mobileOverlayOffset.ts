export const mobileAttributionGapEm = 0.5;
export const legendBottomGapPx = 8;
export const compareLabelBottomGapPx = 16;

export const mobileAttributionBottomOffset
  = `calc(var(--m-sheet-offset, 0px) + ${mobileAttributionGapEm}em + var(--m-attribution-height, 0px))`;

export const desktopAttributionBottomOffset
  = `calc(var(--spacing-panel-inset) + var(--m-attribution-height, 0px))`;
