import { formatSignedPercentPoint } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { cn } from '@/lib/cn';
import { formatPeriodEndMeta } from '@/lib/formatDate';
import type { ChangeActivityLevel, Insight } from '@/types/insight';

interface KeyFiguresProps {
  insight: Insight;
  size?: 'lg' | 'md';
}

interface Figure {
  label: string;
  value: string | null;
  unit: string | null;
  note: string;
  dateMeta: string | null;
  emptyTitle: string | null;
  wordValue?: boolean;
}

const activityLevelLabels: Record<ChangeActivityLevel, string> = {
  active: '활발',
  normal: '보통',
  little: '적음',
};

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
  const latestPeriod = change.periods[0];
  return {
    label: '개발 징후',
    value: activityLevelLabels[change.activity_level],
    unit: null,
    note: `${latestPeriod.from_year}–${latestPeriod.to_year}`,
    dateMeta: formatPeriodEndMeta(insight.as_of.satellite_period),
    emptyTitle: null,
    wordValue: true,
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
          ? 'grid-rows-[18px_48px_54px] gap-2 px-4 py-6 first:pl-panel-padding-x'
          : 'grid-rows-[18px_36px_36px] gap-1.5 px-3 py-4 first:pl-5',
      )}
    >
      <span className="truncate text-label text-foreground-muted">{figure.label}</span>
      {figure.value !== null
        ? (
            <span
              className={cn(
                'flex h-full items-end gap-[3px] text-foreground',
                figure.wordValue
                  ? (size === 'lg' ? 'text-title-md' : 'text-title-sm')
                  : cn('tabular-nums', size === 'lg' ? 'text-number-xl' : 'text-number-md'),
              )}
            >
              {figure.value}
              {figure.unit && <span className="text-label font-medium text-foreground-muted">{figure.unit}</span>}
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

export function KeyFigures({ insight, size = 'lg' }: KeyFiguresProps) {
  const figures = [greenFigure(insight), changeFigure(insight), crimeFigure(insight)];

  return (
    <div
      className={cn(
        'grid grid-cols-3 border-t border-b border-border',
        size === 'lg' ? 'mt-10 -mx-panel-padding-x' : 'mt-5 -mx-5',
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
