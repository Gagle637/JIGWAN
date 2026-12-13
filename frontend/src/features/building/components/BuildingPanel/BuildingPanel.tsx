import type { ReactNode } from 'react';
import { useEffect, useRef } from 'react';
import { faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { ApiError } from '@/api/fetch';
import { Disclaimer } from '@/components/ui/Disclaimer';
import { buildingPanelWidthCss } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';

import { ChangeCard } from './ChangeCard';
import { CrimeCard } from './CrimeCard';
import { GreenCard } from './GreenCard';
import { KeyFigures } from './KeyFigures';
import { MyMarkCard } from './MyMarkCard';
import { PanelHead } from './PanelHead';
import { PanelSkeleton } from './PanelSkeleton';
import { PanelStateMessage } from './PanelStateMessage';
import { SpecCard } from './SpecCard';
import { TradesCard } from './TradesCard';

interface BuildingPanelProps {
  reportListSlot: ReactNode;
  reportDetailSlot: ReactNode;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'BUILDING_NOT_FOUND') return '건물을 찾을 수 없어요.';
    if (error.code === 'RATE_LIMITED') return '요청이 많아요. 잠시 후 다시 시도해주세요.';
  }
  return '건물 정보를 불러올 수 없어요.';
}

export function BuildingPanel({ reportListSlot, reportDetailSlot }: BuildingPanelProps) {
  const { buildingId, radius, setRadius, clear } = useBuildingSelection();
  const { data: insight, isPending, isFetching, isError, error, refetch } = useInsightQuery(
    buildingId,
    radius,
  );
  const emptyTitleRef = useRef<HTMLHeadingElement>(null);
  const previousBuildingIdRef = useRef(buildingId);

  useEffect(() => {
    const previousBuildingId = previousBuildingIdRef.current;
    previousBuildingIdRef.current = buildingId;
    if (previousBuildingId !== null && buildingId === null) {
      emptyTitleRef.current?.focus();
    }
  }, [buildingId]);

  return (
    <aside
      className="absolute inset-y-0 right-0 flex flex-col border-l border-border bg-surface"
      style={{ width: buildingPanelWidthCss }}
    >
      {buildingId !== null && (
        <button
          type="button"
          aria-label="건물 선택 해제"
          onClick={clear}
          className="absolute right-4 top-3 z-10 flex h-10 w-10 items-center justify-center bg-surface text-foreground-muted hover:text-foreground"
        >
          <FontAwesomeIcon icon={faXmark} className="h-4 w-4" />
        </button>
      )}

      <div className="flex-1 overflow-y-auto px-10 pt-10 pb-8">
        {buildingId === null && <PanelStateMessage variant="empty" titleRef={emptyTitleRef} />}

        {buildingId !== null && reportDetailSlot}

        {buildingId !== null && !reportDetailSlot && (
          <>
            {isPending && !insight && <PanelSkeleton />}
            {isError && !insight && (
              <PanelStateMessage variant="error" description={errorMessage(error)} onRetry={() => refetch()} />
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
          </>
        )}
      </div>
    </aside>
  );
}
