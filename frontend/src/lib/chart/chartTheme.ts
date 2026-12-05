export function readThemeColor(cssVariable: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(cssVariable).trim();
}
