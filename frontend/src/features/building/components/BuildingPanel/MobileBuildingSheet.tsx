import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom';

import { BottomSheet } from '@/components/ui/BottomSheet/BottomSheet';
import type { SheetSnapPoint } from '@/components/ui/BottomSheet/BottomSheet';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { pushMobileLocationState, readMobileLocationState } from '@/lib/mobileLocationState';

import { BuildingPanelBody } from './BuildingPanelBody';

interface MobileBuildingSheetProps {
  reportListSlot: ReactNode;
  onHeightChange?: (heightPx: number) => void;
}

function SheetHeader({ name }: { name: string }) {
  return (
    <div className="flex h-[52px] flex-none items-center border-b border-border pl-5 pr-2">
      <span className="min-w-0 flex-1 truncate font-serif text-title-md text-foreground">{name}</span>
    </div>
  );
}

function SheetNameRow({ name, onClose }: { name: string; onClose: () => void }) {
  return (
    <div className="flex items-start gap-3 px-5">
      <h2 className="min-w-0 flex-1 truncate font-serif text-title-lg text-foreground">{name}</h2>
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

export function MobileBuildingSheet({ reportListSlot, onHeightChange }: MobileBuildingSheetProps) {
  const { buildingId, radius, setRadius, clear } = useBuildingSelection();
  const { data: insight, isPending, isFetching, isError, error, refetch } = useInsightQuery(
    buildingId,
    radius,
  );
  const location = useLocation();
  const navigate = useNavigate();
  const navigationType = useNavigationType();
  const mobileState = readMobileLocationState(location.state);
  const hasStackedFlag = Boolean(mobileState.mobileSheetFull || mobileState.mobileFloating);
  const prevRef = useRef({ buildingId, radius, hasStackedFlag });
  // 누른 시점의 buildingId를 기억해, 닫히는 도중(또는 닫힌 뒤) 다른 건물을 고르면 새
  // BottomSheet가 처음부터 닫힌 채로 뜨지 않게 한다 — bool 하나로 두면 버튼을 누른 뒤
  // buildingId가 바뀌어도 그 값이 그대로 남아 새 시트의 첫 렌더에 그대로 전달된다.
  const [closeRequestedForId, setCloseRequestedForId] = useState<number | null>(null);

  // 닫힌 뒤(buildingId가 null인 동안) 지워 둔다 — 안 지우면 같은 건물을 다시 고를 때
  // closeRequestedForId가 그 새 buildingId와 우연히 같아져 또 바로 닫혀 버린다.
  useEffect(() => {
    if (buildingId === null) setCloseRequestedForId(null);
  }, [buildingId]);

  useEffect(() => {
    const prev = prevRef.current;
    prevRef.current = { buildingId, radius, hasStackedFlag };

    // 전체(또는 3단계의 레이어·내 건물 시트)를 닫는 뒤로 가기(×·쓸기·브라우저 뒤로 가기 전부
    // navigate(-1) 계열의 POP)가 같은 건물 안에서 일어났다면, 그사이 반경을 바꿨어도 그 값을
    // 지킨다 — 뒤로 가기로 더 이전 엔트리에 얼어붙은 반경으로 되돌아가지 않게.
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
  const name = insight?.building.name ?? insight?.building.address ?? '선택한 건물';

  function handleSnapPointChange(next: SheetSnapPoint) {
    if (next === 'full') {
      pushMobileLocationState(navigate, location, { mobileSheetFull: true });
      return;
    }
    if (isFull) navigate(-1);
  }

  function handleRequestClose() {
    setCloseRequestedForId(buildingId);
  }

  return (
    <BottomSheet
      key={buildingId}
      snapPoint={snapPoint}
      onSnapPointChange={handleSnapPointChange}
      onClose={clear}
      closeRequested={closeRequestedForId === buildingId}
      onHeightChange={onHeightChange}
      headerSlot={
        snapPoint === 'full'
          ? <SheetHeader name={name} />
          : <SheetNameRow name={name} onClose={handleRequestClose} />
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
