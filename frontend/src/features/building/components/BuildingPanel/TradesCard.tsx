import { InfoSection } from '@/components/ui/InfoSection';
import { formatCount } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { formatSyncMeta } from '@/lib/formatDate';
import type { Insight } from '@/types/insight';

import { MissingDataCard } from './MissingDataCard';
import { TradesChart } from './TradesChart';

interface TradesCardProps {
  insight: Insight;
}

const sectionTitle = '실거래';

export function TradesCard({ insight }: TradesCardProps) {
  const sectionMessage = getSectionMessage(insight.status, 'trades', insight.missing);

  if (sectionMessage || !insight.trades) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { trades } = insight;
  return (
    <InfoSection title={sectionTitle} meta={formatSyncMeta(insight.as_of.trade_synced_at)}>
      <p className="text-xs text-foreground-muted">반경 500m, 최근 24개월, 매매 기준</p>
      {trades.count > 0
        ? (
            <>
              <p className="mt-2 text-sm">{`거래 ${formatCount(trades.count)}`}</p>
              <div className="mt-2">
                <TradesChart trades={trades} />
              </div>
            </>
          )
        : (
            <p className="mt-2 text-sm text-foreground-muted">최근 24개월 매매 거래 없음</p>
          )}
    </InfoSection>
  );
}
