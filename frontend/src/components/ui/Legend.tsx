import { cn } from '@/lib/cn';
import type { MapLayerLegendItem } from '@/types/layer';

interface LegendProps {
  title: string;
  items: MapLayerLegendItem[];
  currentNo: number | null;
  ariaLabel: string;
  compact?: boolean;
}

interface LegendBarProps {
  sorted: MapLayerLegendItem[];
  currentNo: number | null;
  className: string;
  role?: string;
  ariaLabel?: string;
}

function LegendBar({ sorted, currentNo, className, role, ariaLabel }: LegendBarProps) {
  return (
    <div className={className} role={role} aria-label={ariaLabel}>
      {sorted.map((item) => (
        <span
          key={item.no}
          style={{ backgroundColor: item.color }}
          className={cn(item.no === currentNo && 'relative z-10 outline outline-2 outline-offset-1 outline-foreground')}
        />
      ))}
    </div>
  );
}

export function Legend({ title, items, currentNo, ariaLabel, compact }: LegendProps) {
  const sorted = [...items].sort((a, b) => a.no - b.no);

  if (compact) {
    return (
      <div className="flex h-6 items-center gap-1.5">
        <span className="whitespace-nowrap text-label text-foreground-muted">{title}</span>
        <span className="text-caption tabular-nums text-foreground-muted" aria-hidden="true">{sorted[0]?.no}</span>
        <LegendBar
          sorted={sorted}
          currentNo={currentNo}
          className="grid h-2.5 w-16 flex-none grid-cols-10"
          role="img"
          ariaLabel={ariaLabel}
        />
        <span className="text-caption tabular-nums text-foreground-muted" aria-hidden="true">{sorted[sorted.length - 1]?.no}</span>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-1.5">
      <div className="text-label text-foreground-muted">{title}</div>
      <LegendBar sorted={sorted} currentNo={currentNo} className="grid h-2.5 grid-cols-10" role="img" ariaLabel={ariaLabel} />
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
