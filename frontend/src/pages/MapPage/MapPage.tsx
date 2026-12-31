import { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import type { SheetSnapPoint } from '@/components/ui/BottomSheet/BottomSheet';
import { ErrorState } from '@/components/ui/ErrorState';
import { BeforeAfterSwipeControl } from '@/features/building/components/BeforeAfterSwipeControl';
import { BeforeAfterSwipeLayer } from '@/features/building/components/BeforeAfterSwipeLayer';
import { BuildingClickHandler } from '@/features/building/components/BuildingClickHandler';
import { BuildingHighlightLayer } from '@/features/building/components/BuildingHighlightLayer';
import { BuildingPanel } from '@/features/building/components/BuildingPanel/BuildingPanel';
import { BuildingSearch } from '@/features/building/components/BuildingSearch/BuildingSearch';
import { ChangeAreasLayer } from '@/features/building/components/ChangeAreasLayer';
import { ChangeCompareController } from '@/features/building/components/ChangeCompareController';
import { ChangeLegendRow } from '@/features/building/components/ChangeLegendRow';
import { MapPanOnSelection } from '@/features/building/components/MapPanOnSelection';
import { MobileRevealClickedBuilding } from '@/features/building/components/MobileRevealClickedBuilding';
import { RadiusLayer } from '@/features/building/components/RadiusLayer';
import { getMobilePanPadding, mobileTopInsetPx } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useChangeLegendPeriods } from '@/features/building/useChangeLegendPeriods';
import { FavoritesPanel } from '@/features/favorites/components/FavoritesPanel';
import { MyBuildingsLayer } from '@/features/favorites/components/MyBuildingsLayer';
import { AnalysisTileLayers } from '@/features/map/components/AnalysisTileLayers';
import { BackgroundLayer } from '@/features/map/components/BackgroundLayer';
import { BuildingLayer } from '@/features/map/components/BuildingLayer';
import { LayerControl } from '@/features/map/components/LayerControl/LayerControl';
import { MapLegendOverlay } from '@/features/map/components/MapLegendOverlay';
import { MapProvider } from '@/features/map/components/MapProvider';
import { useLayersQuery } from '@/features/map/queries';
import { zoomControlCollapsedPanelTopCss } from '@/features/map/zoomControlLayout';
import { apiErrorMessage } from '@/features/report/apiErrorMessage';
import { ReportDetail } from '@/features/report/components/ReportDetail/ReportDetail';
import { ReportGenerationTracker } from '@/features/report/components/ReportGenerationTracker/ReportGenerationTracker';
import { ReportList } from '@/features/report/components/ReportList/ReportList';
import { useReportCreation } from '@/features/report/useReportCreation';
import { useReportSelection } from '@/features/report/useReportSelection';
import { appendDongName } from '@/lib/dongName';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBuildingPanelStore } from '@/stores/buildingPanelStore';

import { MobileMapOverlay } from './MobileMapOverlay';

export function MapPage() {
  const { isError, refetch } = useLayersQuery();
  const { buildingId, radius, select, clear } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const hasChangeLegendRow = useChangeLegendPeriods() !== null;
  const { reportId, openReport, closeReport } = useReportSelection();
  const isAuthenticated = useIsAuthenticated();
  const reportCreation = useReportCreation(buildingId, radius, isAuthenticated, openReport);
  const [, setSearchParams] = useSearchParams();
  const location = useLocation();
  const searchInputRef = useRef<HTMLInputElement>(null);
  const isMinimized = useBuildingPanelStore((state) => state.isMinimized);
  const setMinimized = useBuildingPanelStore((state) => state.setMinimized);
  const minimizeButtonRef = useRef<HTMLButtonElement>(null);
  const expandButtonRef = useRef<HTMLButtonElement>(null);
  const previousIsMinimizedRef = useRef(isMinimized);
  const isMobile = useIsMobile();
  const [mobileSheetHeightPx, setMobileSheetHeightPx] = useState(0);
  // mobileSheetHeightPx(패딩용)와 달리 닫히는 동안·닫힌 뒤에는 0으로 돌아가야 해서 따로 둔다.
  const [mobileSheetVisibleHeightPx, setMobileSheetVisibleHeightPx] = useState(0);
  // location.state의 mobileSheetFull은 즉시 바뀌지만 padding은 시트가 다시 재보고해야 바뀐다 —
  // 그 사이(전체→절반 전환 중) 다시 맞추기를 늦춰 전체 기준 padding으로 잘못 fit하는 것을 막는다.
  const [mobileSheetReportedFull, setMobileSheetReportedFull] = useState(false);
  const isMobileSheetFull = readMobileLocationState(location.state).mobileSheetFull === true;
  const mobilePanPadding = useMemo(
    () => getMobilePanPadding(mobileSheetHeightPx, mobileTopInsetPx),
    [mobileSheetHeightPx],
  );

  function handleSheetHeightChange(heightPx: number, snapPoint: SheetSnapPoint) {
    setMobileSheetHeightPx(heightPx);
    setMobileSheetReportedFull(snapPoint === 'full');
  }

  useEffect(() => {
    if (buildingId === null) {
      setMobileSheetHeightPx(0);
      setMobileSheetReportedFull(false);
      // ×·로고·뒤로 가기 등 어떤 방법으로 선택이 풀려도 다음 건물은 펼친 상태로 시작한다.
      setMinimized(false);
    }
  }, [buildingId, setMinimized]);

  useEffect(() => {
    if (previousIsMinimizedRef.current === isMinimized) return;
    previousIsMinimizedRef.current = isMinimized;
    if (isMinimized) expandButtonRef.current?.focus();
    else minimizeButtonRef.current?.focus();
  }, [isMinimized]);

  useEffect(() => {
    if (!isMobile) return undefined;
    document.documentElement.style.setProperty('--m-sheet-offset', `${mobileSheetVisibleHeightPx}px`);
    return () => {
      document.documentElement.style.removeProperty('--m-sheet-offset');
    };
  }, [isMobile, mobileSheetVisibleHeightPx]);

  useEffect(() => {
    if (isMobile || !isMinimized || buildingId === null) return undefined;
    document.documentElement.style.setProperty('--m-zoom-top', zoomControlCollapsedPanelTopCss);
    return () => {
      document.documentElement.style.removeProperty('--m-zoom-top');
    };
  }, [isMobile, isMinimized, buildingId]);

  function handleCloseBuildingPanel() {
    clear();
    searchInputRef.current?.focus();
  }

  function handleMinimizeBuildingPanel() {
    setMinimized(true);
  }

  function handleExpandBuildingPanel() {
    setMinimized(false);
  }

  function handleOpenTrackedReport(targetBuildingId: number, targetReportId: number) {
    setMinimized(false);
    // select()와 openReport()를 따로 호출하면 둘 다 setSearchParams를 쓰면서도 서로의
    // 변경 전 검색 파라미터를 기준으로 계산해 하나가 다른 하나를 덮어쓴다 — b·report를
    // 한 번에 같이 바꿔야 한다.
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set('b', String(targetBuildingId));
      next.set('report', String(targetReportId));
      return next;
    });
  }

  const previousBuildingIdRef = useRef(buildingId);
  const previousReportIdRef = useRef(reportId);
  useEffect(() => {
    const previousBuildingId = previousBuildingIdRef.current;
    const previousReportId = previousReportIdRef.current;
    previousBuildingIdRef.current = buildingId;
    previousReportIdRef.current = reportId;
    // 리포트를 연 채 다른 건물을 고르거나(b가 바뀜) 패널을 닫으면(buildingId가 null) 엉뚱한
    // 건물의 리포트가 새 패널에 뜨는 것을 막는다. 첫 렌더(진입 시 ?b=&report=)에는 안 바뀐다.
    // previousReportId로 판정해야, 추적 알림의 [열기]처럼 건물·리포트를 한 번에 같이 여는
    // 경우(바뀌기 전엔 리포트가 안 열려 있었음)까지 닫아버리지 않는다.
    if (previousBuildingId !== buildingId && previousReportId !== null) {
      closeReport();
    }
  }, [buildingId, reportId, closeReport]);

  const reportListSlot = buildingId !== null
    ? (
        <ReportList
          buildingId={buildingId}
          list={reportCreation.list}
          isLocked={reportCreation.isLocked}
          hasGenerating={reportCreation.hasGenerating}
          prompt={reportCreation.prompt}
          setPrompt={reportCreation.setPrompt}
          createErrorMessage={
            reportCreation.createMutation.isError
              ? apiErrorMessage(reportCreation.createMutation.error)
              : null
          }
          onCreateTemplate={reportCreation.handleCreateTemplate}
          onCreateCustom={reportCreation.handleCreateCustom}
          onOpenReport={openReport}
        />
      )
    : null;
  const reportDetailSlot = buildingId !== null && reportId !== null
    ? (
        <ReportDetail
          buildingId={buildingId}
          reportId={reportId}
          title={
            insight
              ? appendDongName(insight.building.name ?? insight.building.address ?? '선택한 건물', insight.building.dong_name)
              : '선택한 건물'
          }
          address={insight?.building.address ?? null}
          onBack={closeReport}
          onClose={handleCloseBuildingPanel}
          onRetry={(newReportId) => openReport(newReportId, { replace: true })}
          onMinimize={handleMinimizeBuildingPanel}
          minimizeButtonRef={minimizeButtonRef}
        />
      )
    : null;

  return (
    <MapProvider>
      <BackgroundLayer />
      <BuildingLayer />
      <AnalysisTileLayers />
      <BuildingClickHandler />
      <BuildingHighlightLayer />
      <RadiusLayer />
      <ChangeAreasLayer />
      <ChangeCompareController />
      <MyBuildingsLayer />
      <BeforeAfterSwipeLayer />
      <BeforeAfterSwipeControl />
      {isMobile
        ? (
            <>
              <MapPanOnSelection
                padding={mobilePanPadding}
                suspendRefit={isMobileSheetFull || mobileSheetReportedFull}
                isPaddingReady={mobileSheetHeightPx > 0}
              />
              <MobileRevealClickedBuilding sheetHeightPx={mobileSheetHeightPx} isPaddingReady={mobileSheetHeightPx > 0} />
            </>
          )
        : <MapPanOnSelection isMinimized={isMinimized} />}
      {isMobile
        ? (
            <MobileMapOverlay
              searchInputRef={searchInputRef}
              reportListSlot={reportListSlot}
              onSelectBuilding={select}
              onSheetHeightChange={handleSheetHeightChange}
              onSheetVisibleHeightChange={setMobileSheetVisibleHeightPx}
            />
          )
        : (
            <>
              <BuildingPanel
                reportListSlot={reportListSlot}
                reportDetailSlot={reportDetailSlot}
                searchInputRef={searchInputRef}
                isMinimized={isMinimized}
                onMinimize={handleMinimizeBuildingPanel}
                onExpand={handleExpandBuildingPanel}
                minimizeButtonRef={minimizeButtonRef}
                expandButtonRef={expandButtonRef}
              />
              <div className="absolute top-map-control-inset left-map-control-inset z-30 flex items-start gap-2">
                <BuildingSearch inputRef={searchInputRef} isCompact={reportId !== null && !isMinimized} />
                <LayerControl />
                <FavoritesPanel onSelectBuilding={select} />
              </div>
            </>
          )}
      <MapLegendOverlay
        currentCrimeGrade={insight?.crime?.near_grad ?? null}
        changeLegendSlot={hasChangeLegendRow ? <ChangeLegendRow /> : null}
      />
      <ReportGenerationTracker onOpen={handleOpenTrackedReport} />
      {isError && (
        <ErrorState
          className="absolute inset-0 z-20 bg-surface/90"
          message="지도 레이어를 불러올 수 없습니다."
          onRetry={() => refetch()}
        />
      )}
    </MapProvider>
  );
}
