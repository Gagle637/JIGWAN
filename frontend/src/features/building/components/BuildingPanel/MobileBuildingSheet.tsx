import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { faLocationDot, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom';

import { BottomSheet } from '@/components/ui/BottomSheet/BottomSheet';
import type { SheetSnapPoint } from '@/components/ui/BottomSheet/BottomSheet';
import { visibleHeightPx } from '@/components/ui/BottomSheet/sheetGeometry';
import { getMobilePanPadding, mobileTopInsetPx } from '@/features/building/panelLayout';
import { panMapToGeometry } from '@/features/building/panMapWithoutZoom';
import { useInsightQuery } from '@/features/building/queries';
import { shortenAddress } from '@/features/building/shortenAddress';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useMapInstance } from '@/features/map/mapContext';
import { cn } from '@/lib/cn';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useMobileFloatingPanelClose } from '@/stores/useMobileFloatingPanelClose';

import { BuildingNameLine } from './BuildingNameLine';
import { BuildingPanelBody } from './BuildingPanelBody';

interface MobileBuildingSheetProps {
  reportListSlot: ReactNode;
  onHeightChange?: (heightPx: number, snapPoint: SheetSnapPoint) => void;
  onVisibleHeightChange?: (heightPx: number) => void;
}

function LocateButton({ onLocate, disabled, className }: { onLocate: () => void; disabled: boolean; className?: string }) {
  return (
    <button
      type="button"
      aria-label="건물 위치로 이동"
      disabled={disabled}
      onClick={onLocate}
      className={cn('grid h-11 w-11 flex-none place-content-center text-foreground-muted disabled:text-foreground-disabled', className)}
    >
      <FontAwesomeIcon icon={faLocationDot} className="h-4 w-4" aria-hidden="true" />
    </button>
  );
}

function SheetHeader({
  name,
  dongName,
  onLocate,
  locateDisabled,
}: {
  name: string;
  dongName: string | null;
  onLocate: () => void;
  locateDisabled: boolean;
}) {
  return (
    <div className="flex h-[52px] flex-none items-center border-b border-border pl-5 pr-2">
      <BuildingNameLine name={name} dongName={dongName} className="min-w-0 flex-1 font-serif text-title-md text-foreground" />
      <LocateButton onLocate={onLocate} disabled={locateDisabled} />
    </div>
  );
}

function SheetNameRow({
  name,
  dongName,
  onClose,
  onLocate,
  locateDisabled,
}: {
  name: string;
  dongName: string | null;
  onClose: () => void;
  onLocate: () => void;
  locateDisabled: boolean;
}) {
  return (
    <div className="flex items-start gap-3 px-5">
      <h2 className="min-w-0 flex-1">
        <BuildingNameLine name={name} dongName={dongName} className="font-serif text-title-lg text-foreground" />
      </h2>
      <LocateButton onLocate={onLocate} disabled={locateDisabled} className="-mt-[3px]" />
      <button
        type="button"
        aria-label="닫기"
        onClick={onClose}
        className="-mt-[3px] -mr-3 grid h-11 w-11 flex-none place-content-center text-foreground-muted"
      >
        <FontAwesomeIcon icon={faXmark} className="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  );
}

export function MobileBuildingSheet({
  reportListSlot,
  onHeightChange,
  onVisibleHeightChange,
}: MobileBuildingSheetProps) {
  const map = useMapInstance();
  const { buildingId, radius, setRadius, clear } = useBuildingSelection();
  const { data: insight, isPending, isFetching, isError, error, refetch } = useInsightQuery(
    buildingId,
    radius,
  );
  const location = useLocation();
  const navigate = useNavigate();
  const navigationType = useNavigationType();
  const { absorb } = useMobileFloatingPanelClose();
  const mobileState = readMobileLocationState(location.state);
  const hasStackedFlag = Boolean(mobileState.mobileSheetFull || mobileState.mobileFloating);
  const prevRef = useRef({ buildingId, radius, hasStackedFlag });
  // 닫히는 도중 다른 건물을 고르면 새 시트가 처음부터 닫힌 채로 뜨지 않게 기억해 둔다.
  const [closeRequestedForId, setCloseRequestedForId] = useState<number | null>(null);

  // 닫힌 뒤 지워야 같은 건물을 다시 고를 때 또 바로 안 닫힌다.
  useEffect(() => {
    if (buildingId === null) setCloseRequestedForId(null);
  }, [buildingId]);

  useEffect(() => {
    const prev = prevRef.current;
    prevRef.current = { buildingId, radius, hasStackedFlag };

    // 뒤로 가기로 같은 건물의 전체 펼침·패널이 닫혔다면 그사이 바꾼 반경을 지킨다.
    const justCollapsedOwnLayer
      = navigationType === 'POP'
        && buildingId === prev.buildingId
        && prev.hasStackedFlag && !hasStackedFlag;

    if (justCollapsedOwnLayer && radius !== prev.radius) {
      setRadius(prev.radius);
    }
  }, [buildingId, radius, hasStackedFlag, navigationType, setRadius]);

  if (buildingId === null) return null;

  const isFull = mobileState.mobileSheetFull === true;
  const snapPoint: SheetSnapPoint = isFull ? 'full' : 'half';
  const name = insight?.building.name
    ?? (insight?.building.address ? shortenAddress(insight.building.address) : null)
    ?? '선택한 건물';
  const dongName = insight?.building.dong_name ?? null;

  function handleSnapPointChange(next: SheetSnapPoint) {
    if (next === 'full') {
      const nav = absorb({ mobileSheetFull: true });
      navigate(location.pathname + location.search, { replace: nav.replace, state: nav.state });
      return;
    }
    if (isFull) navigate(-1);
  }

  function handleRequestClose() {
    setCloseRequestedForId(buildingId);
  }

  function handleLocate() {
    if (!map || !insight) return;
    if (isFull) navigate(-1);
    const mapHeightPx = map.getSize()?.[1] ?? 0;
    const padding = getMobilePanPadding(visibleHeightPx('half', mapHeightPx), mobileTopInsetPx);
    panMapToGeometry(map, insight.building.geometry, { padding, mode: 'center' });
  }

  return (
    <BottomSheet
      contentKey={buildingId}
      snapPoint={snapPoint}
      onSnapPointChange={handleSnapPointChange}
      onClose={clear}
      closeRequested={closeRequestedForId === buildingId}
      onHeightChange={onHeightChange}
      onVisibleHeightChange={onVisibleHeightChange}
      headerSlot={
        snapPoint === 'full'
          ? <SheetHeader name={name} dongName={dongName} onLocate={handleLocate} locateDisabled={!insight} />
          : (
              <SheetNameRow
                name={name}
                dongName={dongName}
                onClose={handleRequestClose}
                onLocate={handleLocate}
                locateDisabled={!insight}
              />
            )
      }
    >
      {!insight && (
        <BuildingPanelBody
          insight={insight}
          isPending={isPending}
          isFetching={isFetching}
          isError={isError}
          error={error}
          radius={radius}
          onRadiusChange={setRadius}
          onRetry={() => refetch()}
          reportListSlot={null}
          compact
        />
      )}
      {insight && (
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
          keyFiguresSize="md"
          hideName
        />
      )}
    </BottomSheet>
  );
}
