import type { ReactNode } from 'react';

import { ApiError } from '@/api/fetch';
import { Disclaimer } from '@/components/ui/Disclaimer';
import { StateMessage } from '@/components/ui/StateMessage';
import type { Insight, Radius } from '@/types/insight';

import { ChangeCard } from './ChangeCard';
import { CrimeCard } from './CrimeCard';
import { GreenCard } from './GreenCard';
import { KeyFigures } from './KeyFigures';
import { MyMarkCard } from './MyMarkCard';
import { PanelHead, PanelHeadDetails } from './PanelHead';
import { PanelSkeleton } from './PanelSkeleton';
import { SpecCard } from './SpecCard';
import { TradesCard } from './TradesCard';

interface BuildingPanelBodyProps {
  insight: Insight | undefined;
  isPending: boolean;
  isFetching: boolean;
  isError: boolean;
  error: unknown;
  radius: Radius;
  onRadiusChange: (radius: Radius) => void;
  onRetry: () => void;
  reportListSlot: ReactNode;
  keyFiguresSize?: 'lg' | 'md';
  compact?: boolean;
  hideName?: boolean;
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

export function BuildingPanelBody({
  insight,
  isPending,
  isFetching,
  isError,
  error,
  radius,
  onRadiusChange,
  onRetry,
  reportListSlot,
  keyFiguresSize = 'lg',
  compact = false,
  hideName = false,
}: BuildingPanelBodyProps) {
  return (
    <>
      {isPending && !insight && <PanelSkeleton />}
      {isError && !insight && (
        <StateMessage
          variant="error"
          compact={compact}
          title="정보를 불러오지 못했어요"
          description={errorMessage(error)}
          onRetry={isRetryable(error) ? onRetry : undefined}
        />
      )}
      {insight && (
        <>
          {hideName
            ? <PanelHeadDetails insight={insight} radius={radius} onRadiusChange={onRadiusChange} />
            : <PanelHead insight={insight} radius={radius} onRadiusChange={onRadiusChange} />}
          {isFetching && !isPending && (
            <p className="mt-2 text-label text-foreground-muted">갱신 중...</p>
          )}
          <KeyFigures insight={insight} size={keyFiguresSize} />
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
  );
}
