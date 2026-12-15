import { formatSignedPercentPoint } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { formatPeriodEndMeta } from '@/lib/formatDate';
import type { Insight } from '@/types/insight';

interface KeyFiguresProps {
  insight: Insight;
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
    note: `시·구 평균 대비 ${formatSignedPercentPoint(green.diff_pp)}`,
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
  const nearest = change.areas.length > 0
    ? Math.min(...change.areas.map((area) => area.distance_m))
    : null;
  return {
    label: '개발 징후',
    value: String(change.areas.length),
    unit: '건',
    note: nearest !== null ? `${nearest.toLocaleString('ko-KR')}m 거리` : '변화 없음',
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
    note: '반경 안 최고 등급 · 최근 1년',
    dateMeta: formatPeriodEndMeta(insight.as_of.crime_data_period),
    emptyTitle: null,
  };
}

function FigureCell({ figure }: { figure: Figure }) {
  return (
    <div className="grid grid-rows-[18px_48px_54px] gap-2 px-4 py-6">
      <span className="truncate text-label text-foreground-muted">{figure.label}</span>
      {figure.value !== null
        ? (
            <span className="flex items-baseline gap-[3px] text-number-xl tabular-nums text-foreground">
              {figure.value}
              <span className="text-label font-medium text-foreground-muted">{figure.unit}</span>
            </span>
          )
        : (
            <span className="flex items-end pb-1.5 text-body text-foreground-muted">{figure.emptyTitle}</span>
          )}
      <div className="flex h-full flex-col overflow-hidden text-label text-foreground-muted">
        <span className="line-clamp-2 break-keep">{figure.note}</span>
        {figure.dateMeta && <span className="mt-auto text-caption">{figure.dateMeta}</span>}
      </div>
    </div>
  );
}

export function KeyFigures({ insight }: KeyFiguresProps) {
  const figures = [greenFigure(insight), changeFigure(insight), crimeFigure(insight)];

  return (
    <div
      className="mt-10 -mx-4 grid grid-cols-3 border-t border-b border-border"
      role="list"
      aria-label={`반경 ${insight.radius_m}m 핵심 숫자`}
    >
      {figures.map((figure, index) => (
        <div key={figure.label} role="listitem" className={index > 0 ? 'border-l border-border' : undefined}>
          <FigureCell figure={figure} />
        </div>
      ))}
    </div>
  );
}
