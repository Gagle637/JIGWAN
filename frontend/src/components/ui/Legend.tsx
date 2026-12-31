import { cn } from '@/lib/cn';
import type { MapLayerLegendItem } from '@/types/layer';

interface LegendProps {
  title: string;
  items: MapLayerLegendItem[];
  currentNo: number | null;
  ariaLabel: string;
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

export function Legend({ title, items, currentNo, ariaLabel }: LegendProps) {
  const sorted = [...items].sort((a, b) => a.no - b.no);

  return (
    <>
      <span className="whitespace-nowrap text-foreground-muted">{title}</span>
      <div className="flex items-center justify-end gap-1.5">
        <span className="tabular-nums text-foreground-muted" aria-hidden="true">{sorted[0]?.no}</span>
        <LegendBar
          sorted={sorted}
          currentNo={currentNo}
          className="grid h-2.5 w-16 flex-none grid-cols-10"
          role="img"
          ariaLabel={ariaLabel}
        />
        <span className="tabular-nums text-foreground-muted" aria-hidden="true">{sorted[sorted.length - 1]?.no}</span>
      </div>
    </>
  );
}
