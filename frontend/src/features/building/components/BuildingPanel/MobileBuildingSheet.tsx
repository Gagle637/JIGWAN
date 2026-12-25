import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { faChevronDown, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom';

import { BottomSheet } from '@/components/ui/BottomSheet/BottomSheet';
import type { SheetSnapPoint } from '@/components/ui/BottomSheet/BottomSheet';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { cn } from '@/lib/cn';
import { pushMobileLocationState, readMobileLocationState } from '@/lib/mobileLocationState';
import { useMobileSheetStore } from '@/stores/mobileSheetStore';

import { BuildingPanelBody } from './BuildingPanelBody';
import { KeyFigures } from './KeyFigures';
import { PanelHead } from './PanelHead';

interface MobileBuildingSheetProps {
  reportListSlot: ReactNode;
  onHeightChange?: (heightPx: number) => void;
}

function SheetHeader({
  name,
  onClose,
  onCollapse,
}: {
  name: string;
  onClose?: () => void;
  onCollapse?: () => void;
}) {
  return (
    <div
      className={cn(
        'flex flex-none items-center border-b border-border',
        onCollapse ? 'h-[52px] gap-2 pr-2 pl-5' : 'h-11 gap-3 px-5',
      )}
    >
      <span className="min-w-0 flex-1 truncate font-serif text-title-md text-foreground">{name}</span>
      {onClose && (
        <button
          type="button"
          aria-label="닫기"
          onClick={onClose}
          className="grid h-11 w-11 flex-none place-content-center text-foreground-muted"
        >
          <FontAwesomeIcon icon={faXmark} className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
      {onCollapse && (
        <button
          type="button"
          aria-label="절반으로 접기"
          onClick={onCollapse}
          className="inline-flex h-11 flex-none items-center gap-1 px-3 text-[14px] leading-5 font-medium text-foreground"
        >
          <FontAwesomeIcon icon={faChevronDown} className="h-3 w-3" aria-hidden="true" />
          접기
        </button>
      )}
    </div>
  );
}

export function MobileBuildingSheet({ reportListSlot, onHeightChange }: MobileBuildingSheetProps) {
  const { buildingId, radius, setRadius, clear } = useBuildingSelection();
  const { data: insight, isPending, isFetching, isError, error, refetch } = useInsightQuery(
    buildingId,
    radius,
  );
  const restingHeight = useMobileSheetStore((state) => state.restingHeight);
  const setRestingHeight = useMobileSheetStore((state) => state.setRestingHeight);
  const location = useLocation();
  const navigate = useNavigate();
  const navigationType = useNavigationType();
  const mobileState = readMobileLocationState(location.state);
  const hasStackedFlag = Boolean(mobileState.mobileSheetFull || mobileState.mobileFloating);
  const prevRef = useRef({ buildingId, radius, hasStackedFlag });

  useEffect(() => {
    if (buildingId !== null) setRestingHeight('half');
  }, [buildingId, setRestingHeight]);

  useEffect(() => {
    const prev = prevRef.current;
    prevRef.current = { buildingId, radius, hasStackedFlag };

    // 전체(또는 3단계의 레이어·내 건물 시트)를 닫는 뒤로 가기(×·끌기·브라우저 뒤로 가기 전부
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
  const snapPoint: SheetSnapPoint = isFull ? 'full' : restingHeight;
  const name = insight?.building.name ?? insight?.building.address ?? '선택한 건물';

  function handleSnapPointChange(next: SheetSnapPoint) {
    if (next === 'full') {
      pushMobileLocationState(navigate, location, { mobileSheetFull: true });
      return;
    }
    if (isFull) {
      navigate(-1);
      return;
    }
    setRestingHeight(next);
  }

  function handleClose() {
    clear();
  }

  function handleCollapse() {
    navigate(-1);
  }

  return (
    <BottomSheet
      snapPoint={snapPoint}
      onSnapPointChange={handleSnapPointChange}
      onClose={handleClose}
      onHeightChange={onHeightChange}
      headerSlot={
        snapPoint === 'full'
          ? <SheetHeader name={name} onCollapse={handleCollapse} />
          : <SheetHeader name={name} onClose={handleClose} />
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
      {insight && snapPoint === 'peek' && (
        <>
          <h2 className="truncate font-serif text-title-lg text-foreground">{name}</h2>
          <KeyFigures insight={insight} size="md" peek />
        </>
      )}
      {insight && snapPoint === 'half' && (
        <>
          <PanelHead insight={insight} radius={radius} onRadiusChange={setRadius} nameSize="title-lg" />
          <KeyFigures insight={insight} size="md" />
        </>
      )}
      {insight && snapPoint === 'full' && (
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
        />
      )}
    </BottomSheet>
  );
}
