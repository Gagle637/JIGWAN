import { formatSignedPercentPoint } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { cn } from '@/lib/cn';
import { formatPeriodEndMeta } from '@/lib/formatDate';
import type { Insight } from '@/types/insight';

interface KeyFiguresProps {
  insight: Insight;
  size?: 'lg' | 'md';
  peek?: boolean;
}

interface Figure {
  label: string;
  value: string | null;
  unit: string | null;
  note: string;
  dateMeta: string | null;
  emptyTitle: string | null;
}

function greenFigure(insight: Insight): Figure {
  const sectionMessage = getSectionMessage(insight.status, 'green', insight.missing);
  if (sectionMessage || !insight.green) {
    return {
      label: '녹지율',
      value: null,
      unit: null,
      note: sectionMessage?.message ?? '',
      dateMeta: null,
      emptyTitle: sectionMessage?.title ?? '데이터 없음',
    };
  }
  const { green } = insight;
  return {
    label: '녹지율',
    value: green.ratio_pct !== null ? green.ratio_pct.toFixed(1) : null,
    unit: '%',
    note: `시·구 ${formatSignedPercentPoint(green.diff_pp)}`,
    dateMeta: formatPeriodEndMeta(insight.as_of.satellite_period),
    emptyTitle: null,
  };
}

function changeFigure(insight: Insight): Figure {
  const sectionMessage = getSectionMessage(insight.status, 'change', insight.missing);
  if (sectionMessage || !insight.change) {
    return {
      label: '개발 징후',
      value: null,
      unit: null,
      note: sectionMessage?.message ?? '',
      dateMeta: null,
      emptyTitle: sectionMessage?.title ?? '데이터 없음',
    };
  }
  const { change } = insight;
  return {
    label: '개발 징후',
    value: String(change.area_count),
    unit: '건',
    note: change.nearest_distance_m !== null
      ? `${change.nearest_distance_m.toLocaleString('ko-KR')}m 거리`
      : '변화 없음',
    dateMeta: formatPeriodEndMeta(insight.as_of.satellite_period),
    emptyTitle: null,
  };
}

function crimeFigure(insight: Insight): Figure {
  const sectionMessage = getSectionMessage(insight.status, 'crime', insight.missing);
  if (sectionMessage || !insight.crime) {
    return {
      label: '범죄 발생 밀도',
      value: null,
      unit: null,
      note: sectionMessage?.message ?? '',
      dateMeta: null,
      emptyTitle: sectionMessage?.title ?? '데이터 없음',
    };
  }
  const { crime } = insight;
  return {
    label: '범죄 발생 밀도',
    value: String(crime.max_grad),
    unit: '/ 10',
    note: '반경 안 최고 등급',
    dateMeta: formatPeriodEndMeta(insight.as_of.crime_data_period),
    emptyTitle: null,
  };
}

function FigureCell({ figure, size }: { figure: Figure; size: 'lg' | 'md' }) {
  return (
    <div
      className={cn(
        'grid',
        size === 'lg'
          ? 'grid-rows-[18px_48px_54px] gap-2 px-4 py-6'
          : 'grid-rows-[18px_36px_36px] gap-1.5 px-3 py-4 first:pl-5',
      )}
    >
      <span className="truncate text-label text-foreground-muted">{figure.label}</span>
      {figure.value !== null
        ? (
            <span
              className={cn(
                'flex items-baseline gap-[3px] tabular-nums text-foreground',
                size === 'lg' ? 'text-number-xl' : 'text-number-md',
              )}
            >
              {figure.value}
              <span className="text-label font-medium text-foreground-muted">{figure.unit}</span>
            </span>
          )
        : (
            <span className="flex items-end pb-1.5 text-body text-foreground-muted">{figure.emptyTitle}</span>
          )}
      <div
        className={cn(
          'flex h-full flex-col overflow-hidden text-foreground-muted',
          size === 'lg' ? 'text-label' : 'text-caption',
        )}
      >
        <span className="truncate break-keep">{figure.note}</span>
        {figure.dateMeta && <span className="mt-auto text-caption">{figure.dateMeta}</span>}
      </div>
    </div>
  );
}

export function KeyFigures({ insight, size = 'lg', peek = false }: KeyFiguresProps) {
  const figures = [greenFigure(insight), changeFigure(insight), crimeFigure(insight)];

  return (
    <div
      className={cn(
        'grid grid-cols-3 border-t border-border',
        size === 'lg' ? 'mt-10 -mx-4' : peek ? 'mt-3 -mx-5' : 'mt-5 -mx-5',
        !peek && 'border-b',
      )}
      role="list"
      aria-label={`반경 ${insight.radius_m}m 핵심 숫자`}
    >
      {figures.map((figure, index) => (
        <div key={figure.label} role="listitem" className={index > 0 ? 'border-l border-border' : undefined}>
          <FigureCell figure={figure} size={size} />
        </div>
      ))}
    </div>
  );
}
