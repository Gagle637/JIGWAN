import { useState } from 'react';
import { faCheck, faChevronDown } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { Menu } from '@/components/ui/Menu';
import type { MenuItemConfig } from '@/components/ui/Menu';
import { formatChangePeriodRatio } from '@/features/building/changePeriodSelection';
import { useChangeLegendPeriods } from '@/features/building/useChangeLegendPeriods';
import { useIsMobile } from '@/lib/useIsMobile';
import { useChangePeriodStore } from '@/stores/changePeriodStore';
import type { InsightChangePeriod } from '@/types/insight';

const mobileMenuItemHeightPx = 44;

function formatPeriodYearLabel(period: InsightChangePeriod): string {
  return `${period.from_year}–${period.to_year}`;
}

export function ChangeLegendRow() {
  const isMobile = useIsMobile();
  const data = useChangeLegendPeriods();
  const setSelectedPeriod = useChangePeriodStore((state) => state.setSelectedPeriod);
  const [menuAnchor, setMenuAnchor] = useState<{ x: number; y: number } | null>(null);

  if (!data) return null;
  const { periodsWithChange, resolvedPeriod } = data;

  const menuItems: MenuItemConfig[] = periodsWithChange.map((period) => ({
    key: period.period,
    label: `${formatPeriodYearLabel(period)} · ${formatChangePeriodRatio(period)}`,
    icon: period.period === resolvedPeriod.period ? faCheck : undefined,
    onSelect: () => setSelectedPeriod(period.period),
  }));

  return (
    <>
      <div className="flex items-center gap-1.5">
        <span aria-hidden="true" className="relative inline-block h-3 w-3 shrink-0 border border-map-dev-zone">
          <span className="absolute inset-0 bg-map-dev-zone opacity-map-dev-fill" />
          <span className="jg-legend-swatch-hatch absolute inset-0" />
        </span>
        <span className="whitespace-nowrap text-foreground-muted">개발 징후 구역</span>
      </div>
      <div className="relative flex items-center justify-end gap-1">
        {periodsWithChange.length > 1
          ? (
              <button
                type="button"
                className="relative flex items-center gap-1 whitespace-nowrap text-foreground hover:text-foreground-muted"
                onClick={(event) => {
                  const rect = event.currentTarget.getBoundingClientRect();
                  setMenuAnchor({ x: rect.left, y: rect.top });
                }}
              >
                <span aria-hidden="true" className="absolute inset-x-0 -inset-y-[14px]" />
                {formatPeriodYearLabel(resolvedPeriod)}
                <FontAwesomeIcon icon={faChevronDown} className="h-2.5 w-2.5" />
              </button>
            )
          : <span className="whitespace-nowrap text-foreground-muted">{formatPeriodYearLabel(resolvedPeriod)}</span>}
        <Menu
          open={menuAnchor !== null}
          anchor={menuAnchor}
          items={menuItems}
          placement="top"
          itemMinHeightPx={isMobile ? mobileMenuItemHeightPx : undefined}
          onClose={() => setMenuAnchor(null)}
        />
      </div>
    </>
  );
}
