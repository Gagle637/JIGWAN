import type { ReactNode, RefObject } from 'react';

import { ApiError } from '@/api/fetch';
import { Disclaimer } from '@/components/ui/Disclaimer';
import { PanelBar } from '@/components/ui/PanelBar';
import { StateMessage } from '@/components/ui/StateMessage';
import { buildingPanelExpandedWidthCss, buildingPanelWidthCss } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';

import { ChangeCard } from './ChangeCard';
import { CrimeCard } from './CrimeCard';
import { GreenCard } from './GreenCard';
import { KeyFigures } from './KeyFigures';
import { MyMarkCard } from './MyMarkCard';
import { PanelHead } from './PanelHead';
import { PanelSkeleton } from './PanelSkeleton';
import { SpecCard } from './SpecCard';
import { TradesCard } from './TradesCard';

interface BuildingPanelProps {
  reportListSlot: ReactNode;
  reportDetailSlot: ReactNode;
  searchInputRef: RefObject<HTMLInputElement | null>;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'BUILDING_NOT_FOUND') return '건물을 찾을 수 없어요.';
    if (error.code === 'RATE_LIMITED') return '요청이 많아요. 잠시 후 다시 시도해 주세요.';
  }
  return '건물 정보를 불러올 수 없어요.';
}

function isRetryable(error: unknown): boolean {
  return !(error instanceof ApiError && error.code === 'BUILDING_NOT_FOUND');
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
          <div className="flex-1 overflow-y-auto px-10 pt-10 pb-8">
            {isPending && !insight && <PanelSkeleton />}
            {isError && !insight && (
              <StateMessage
                title="정보를 불러오지 못했어요"
                description={errorMessage(error)}
                onRetry={isRetryable(error) ? () => refetch() : undefined}
              />
            )}
            {insight && (
              <>
                <PanelHead insight={insight} radius={radius} onRadiusChange={setRadius} />
                {isFetching && !isPending && (
                  <p className="mt-2 text-label text-foreground-muted">갱신 중...</p>
                )}
                <KeyFigures insight={insight} />
                <MyMarkCard key={insight.building.id} insight={insight} />
                <SpecCard insight={insight} />
                <GreenCard insight={insight} />
                <ChangeCard insight={insight} />
                <TradesCard insight={insight} />
                <CrimeCard insight={insight} />
                {reportListSlot}
                <Disclaimer>기준일은 항목마다 달라요</Disclaimer>
              </>
            )}
          </div>
        </>
      )}
    </aside>
  );
}
