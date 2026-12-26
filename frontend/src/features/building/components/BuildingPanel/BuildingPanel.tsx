import type { ReactNode, RefObject } from 'react';

import { PanelBar } from '@/components/ui/PanelBar';
import {
  buildingPanelExpandedWidthCss,
  buildingPanelWidthCss,
  minimizedPanelBarWidthCss,
} from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { cn } from '@/lib/cn';

import { BuildingPanelBody } from './BuildingPanelBody';
import { MinimizedPanelBar } from './MinimizedPanelBar';

interface BuildingPanelProps {
  reportListSlot: ReactNode;
  reportDetailSlot: ReactNode;
  searchInputRef: RefObject<HTMLInputElement | null>;
  isMinimized: boolean;
  onMinimize: () => void;
  onExpand: () => void;
  minimizeButtonRef: RefObject<HTMLButtonElement | null>;
  expandButtonRef: RefObject<HTMLButtonElement | null>;
}

export function BuildingPanel({
  reportListSlot,
  reportDetailSlot,
  searchInputRef,
  isMinimized,
  onMinimize,
  onExpand,
  minimizeButtonRef,
  expandButtonRef,
}: BuildingPanelProps) {
  const { buildingId, radius, setRadius, clear } = useBuildingSelection();
  const { data: insight, isPending, isFetching, isError, error, refetch } = useInsightQuery(
    buildingId,
    radius,
  );

  if (buildingId === null) return null;

  function handleClose() {
    clear();
    searchInputRef.current?.focus();
  }

  return (
    <aside
      className={cn(
        'absolute top-panel-inset right-panel-inset z-40 flex flex-col border border-border-strong bg-surface',
        !isMinimized && 'bottom-panel-inset',
      )}
      style={{
        width: isMinimized
          ? minimizedPanelBarWidthCss
          : reportDetailSlot
            ? buildingPanelExpandedWidthCss
            : buildingPanelWidthCss,
      }}
    >
      <MinimizedPanelBar
        hidden={!isMinimized}
        name={insight?.building.name ?? null}
        address={insight?.building.address ?? null}
        onExpand={onExpand}
        onClose={handleClose}
        expandButtonRef={expandButtonRef}
      />
      <div hidden={isMinimized} className="flex min-h-0 flex-1 flex-col">
        {reportDetailSlot || (
          <>
            <PanelBar
              title="선택한 건물"
              onMinimize={onMinimize}
              minimizeButtonRef={minimizeButtonRef}
              onClose={handleClose}
            />
            <div className="flex min-h-0 flex-1 flex-col overflow-y-auto p-panel-padding">
              <BuildingPanelBody
                insight={insight}
                isPending={isPending}
                isFetching={isFetching}
                isError={isError}
                error={error}
                radius={radius}
                onRadiusChange={setRadius}
                onRetry={() => refetch()}
                reportListSlot={reportListSlot}
              />
            </div>
          </>
        )}
      </div>
    </aside>
  );
}
