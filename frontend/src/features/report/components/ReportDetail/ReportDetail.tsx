import { useEffect, useState } from 'react';
import type { RefObject } from 'react';
import { faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';
import dancheongBand from '@/assets/brand/dancheong-band.webp';
import { Disclaimer } from '@/components/ui/Disclaimer';
import { PanelBar } from '@/components/ui/PanelBar';
import { Confirm } from '@/components/ui/popup/Confirm';
import { StateMessage } from '@/components/ui/StateMessage';
import { apiErrorMessage } from '@/features/report/apiErrorMessage';
import { useCreateReportMutation, useDeleteReportMutation, useReportDetailQuery } from '@/features/report/queries';
import { formatDate, formatDateTime, formatPeriodMeta, formatSyncMeta } from '@/lib/formatDate';
import { buildLoginPath } from '@/lib/loginRedirect';
import type { ReportDetail as ReportDetailData } from '@/types/report';

import { CustomReportView } from './CustomReportView';
import { TemplateReportView } from './TemplateReportView';

interface ReportDetailProps {
  buildingId: number;
  reportId: number;
  title: string;
  address: string | null;
  onBack: () => void;
  onClose: () => void;
  onRetry: (newReportId: number) => void;
  onMinimize: () => void;
  minimizeButtonRef: RefObject<HTMLButtonElement | null>;
}

function useNowTick(enabled: boolean): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!enabled) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [enabled]);

  return now;
}

function formatElapsed(ms: number): string {
  const totalSeconds = Math.max(0, Math.floor(ms / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}분 ${seconds}초`;
}

function ReportHeader({ title, address, detail }: { title: string; address: string | null; detail: ReportDetailData }) {
  const metaLine = [address, `반경 ${detail.radius_m}m`, `${formatDate(detail.created_at)} 생성`]
    .filter((part): part is string => Boolean(part))
    .join(' · ');

  return (
    <header>
      <p className="text-label text-foreground-muted">지관 입지 리포트</p>
      <h1 className="mt-1 break-words font-serif text-display text-foreground">{title}</h1>
      <p className="mt-2 text-body-sm text-foreground-muted">{metaLine}</p>
      {detail.status === 'ready' && (
        <div
          aria-hidden="true"
          className="relative z-10 -mx-panel-padding-x overflow-hidden"
          style={{
            height: 'var(--dancheong-report)',
            marginTop: 'calc(var(--dancheong-report-lift) * -1)',
            marginBottom: 'calc(var(--dancheong-report-tuck) * -1)',
            background: `url(${dancheongBand}) center / auto 100% no-repeat`,
          }}
        />
      )}
    </header>
  );
}

export function ReportDetail({
  buildingId,
  reportId,
  title,
  address,
  onBack,
  onClose,
  onRetry,
  onMinimize,
  minimizeButtonRef,
}: ReportDetailProps) {
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const location = useLocation();

  const { data: detail, isPending, isError, error } = useReportDetailQuery(
    reportId,
    isAuthenticated && !isRestoring,
  );
  const deleteMutation = useDeleteReportMutation(buildingId);
  const retryMutation = useCreateReportMutation(buildingId);
  const [deleteConfirming, setDeleteConfirming] = useState(false);

  const now = useNowTick(detail?.status === 'generating');

  useEffect(() => {
    if (detail && detail.building_id !== buildingId) onBack();
  }, [detail, buildingId, onBack]);

  function handleRetry() {
    if (!detail) return;
    retryMutation.mutate(
      { radius_m: detail.radius_m, report_type: detail.report_type, prompt: detail.user_prompt ?? undefined },
      { onSuccess: (data) => onRetry(data.report_id) },
    );
  }

  if (!isAuthenticated) {
    return (
      <>
        <PanelBar
          onBack={onBack}
          backLabel="건물 정보"
          onMinimize={onMinimize}
          minimizeButtonRef={minimizeButtonRef}
          onClose={onClose}
        />
        <div className="min-h-0 flex-1 overflow-y-auto py-panel-padding px-panel-padding-x">
          <p className="text-body-sm text-foreground-muted">리포트를 보려면 로그인이 필요해요.</p>
          <Link to={buildLoginPath(location)} className="mt-2 inline-block text-body-sm text-primary underline">
            로그인
          </Link>
        </div>
      </>
    );
  }

  if (isPending) {
    return (
      <>
        <PanelBar
          onBack={onBack}
          backLabel="건물 정보"
          onMinimize={onMinimize}
          minimizeButtonRef={minimizeButtonRef}
          onClose={onClose}
        />
        <div className="min-h-0 flex-1 overflow-y-auto py-panel-padding px-panel-padding-x">
          <p className="text-body-sm text-foreground-muted">불러오는 중...</p>
        </div>
      </>
    );
  }

  if (isError || !detail) {
    const notFound = error instanceof ApiError && (error.status === 404 || error.status === 403);
    return (
      <>
        <PanelBar
          onBack={onBack}
          backLabel="건물 정보"
          onMinimize={onMinimize}
          minimizeButtonRef={minimizeButtonRef}
          onClose={onClose}
        />
        <div className="min-h-0 flex-1 overflow-y-auto py-panel-padding px-panel-padding-x">
          <p className="text-body-sm text-foreground-muted">
            {notFound ? '리포트를 찾을 수 없어요.' : '리포트를 불러올 수 없어요.'}
          </p>
        </div>
      </>
    );
  }

  return (
    <>
      <PanelBar
        onBack={onBack}
        backLabel="건물 정보"
        onDelete={() => setDeleteConfirming(true)}
        deleteLabel="삭제"
        onMinimize={onMinimize}
        minimizeButtonRef={minimizeButtonRef}
        onClose={onClose}
      />
      <div
        className="flex min-h-0 flex-1 flex-col overflow-y-auto py-panel-padding px-panel-padding-x"
        aria-busy={detail.status === 'generating'}
      >
        <Confirm
          open={deleteConfirming}
          onConfirm={() =>
            deleteMutation.mutate(reportId, {
              onSuccess: () => {
                setDeleteConfirming(false);
                onBack();
              },
            })}
          onCancel={() => {
            setDeleteConfirming(false);
            deleteMutation.reset();
          }}
          title="리포트를 삭제할까요?"
          description="삭제하면 되돌릴 수 없어요."
          confirmLabel="삭제"
          variant="danger"
          pending={deleteMutation.isPending}
          error={deleteMutation.isError ? apiErrorMessage(deleteMutation.error) : null}
        />

        <ReportHeader title={title} address={address} detail={detail} />

        {detail.status === 'generating' && (
          <StateMessage
            variant="busy"
            title="리포트를 쓰고 있어요"
            description="로컬 모델이라 몇 분 걸릴 수 있어요. 목록으로 돌아가도 생성은 계속돼요."
            elapsedLabel={`지난 시간 ${formatElapsed(now - new Date(detail.created_at).getTime())}`}
            onBack={onBack}
            backLabel="건물 정보로 돌아가기"
          />
        )}

        {detail.status === 'failed' && (
          <>
            <StateMessage
              variant="error"
              title="리포트를 만들지 못했어요"
              description={detail.error}
              onRetry={handleRetry}
              onBack={onBack}
              backLabel="건물 정보로 돌아가기"
            />
            {retryMutation.isError && (
              <p className="mt-2 text-center text-label text-danger">{apiErrorMessage(retryMutation.error)}</p>
            )}
          </>
        )}

        {detail.status === 'ready' && (
          <div>
            {detail.report_type === 'template'
              ? <TemplateReportView result={detail.result} dataAsOf={detail.data_as_of} />
              : (
                  <CustomReportView
                    result={detail.result}
                    dataAsOf={detail.data_as_of}
                    userPrompt={detail.user_prompt ?? ''}
                  />
                )}

            <details className="group mt-8 border-t border-border">
              <summary className="flex cursor-pointer list-none items-center gap-2 py-4 text-label font-medium text-foreground-muted [&::-webkit-details-marker]:hidden">
                <FontAwesomeIcon
                  icon={faChevronRight}
                  className="h-2.5 w-2.5 transition-transform group-open:rotate-90"
                  aria-hidden="true"
                />
                만든 정보
              </summary>
              <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-3 pb-4 text-body text-foreground">
                <dt>반경</dt>
                <dd className="text-right">{detail.radius_m}m</dd>
                <dt>위성 촬영 기간</dt>
                <dd className="text-right">{detail.data_as_of.satellite_period ?? '-'}</dd>
                <dt>실거래 동기화</dt>
                <dd className="text-right">{formatDateTime(detail.data_as_of.trade_synced_at)}</dd>
                <dt>모델</dt>
                <dd className="text-right">{detail.model}</dd>
                <dt>만든 시각</dt>
                <dd className="text-right">{formatDateTime(detail.created_at)}</dd>
              </dl>
            </details>
            <Disclaimer>
              데이터 기준일{' '}
              {detail.data_as_of.satellite_period === null
                ? '위성 기준일 없음'
                : formatPeriodMeta(detail.data_as_of.satellite_period, '위성')} ·{' '}
              {detail.data_as_of.trade_synced_at === null
                ? '실거래 기준일 없음'
                : formatSyncMeta(detail.data_as_of.trade_synced_at, '실거래 동기화')}
            </Disclaimer>
          </div>
        )}
      </div>
    </>
  );
}
