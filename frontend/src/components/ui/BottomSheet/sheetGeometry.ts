import type { SheetSnapPoint } from './BottomSheet';

export function visibleHeightPx(point: SheetSnapPoint, viewportHeightPx: number): number {
  return point === 'half' ? viewportHeightPx * 0.5 : viewportHeightPx;
}
