import type { ReactNode, RefObject } from 'react';

import { PanelBar } from '@/components/ui/PanelBar';
import { buildingPanelExpandedWidthCss, buildingPanelWidthCss } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';

import { BuildingPanelBody } from './BuildingPanelBody';

interface BuildingPanelProps {
  reportListSlot: ReactNode;
  reportDetailSlot: ReactNode;
  searchInputRef: RefObject<HTMLInputElement | null>;
}

export function BuildingPanel({
  reportListSlot,
  reportDetailSlot,
  searchInputRef,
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
      className="absolute top-panel-inset right-panel-inset bottom-panel-inset z-40 flex flex-col border border-border-strong bg-surface"
      style={{ width: reportDetailSlot ? buildingPanelExpandedWidthCss : buildingPanelWidthCss }}
    >
      {reportDetailSlot || (
        <>
          <PanelBar title="선택한 건물" onClose={handleClose} />
          <div className="flex flex-1 flex-col overflow-y-auto p-panel-padding">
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
    </aside>
  );
}
