import { cn } from '@/lib/cn';
import type { MapLayerLegendItem } from '@/types/layer';

interface LegendProps {
  title: string;
  items: MapLayerLegendItem[];
  currentNo: number | null;
  ariaLabel: string;
}

export function Legend({ title, items, currentNo, ariaLabel }: LegendProps) {
  const sorted = [...items].sort((a, b) => a.no - b.no);

  return (
    <div className="flex flex-col gap-1.5">
      <div className="text-label text-foreground-muted">{title}</div>
      <div className="grid h-2.5 grid-cols-10" role="img" aria-label={ariaLabel}>
        {sorted.map((item) => (
          <span
            key={item.no}
            style={{ backgroundColor: item.color }}
            className={cn(item.no === currentNo && 'relative z-10 outline outline-2 outline-offset-1 outline-foreground')}
          />
        ))}
      </div>
      <div className="grid grid-cols-10 text-center text-caption tabular-nums text-foreground-muted" aria-hidden="true">
        {sorted.map((item) => (
          <span key={item.no}>{item.no}</span>
        ))}
      </div>
      <div className="flex justify-between text-label text-foreground-muted">
        <span>낮음</span>
        <span>높음</span>
      </div>
      {currentNo !== null && (
        <p className="text-label text-foreground">
          선택한 건물 50m 안 {currentNo}등급 / {items.length}
        </p>
      )}
    </div>
  );
}
