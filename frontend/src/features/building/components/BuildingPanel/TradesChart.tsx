import { Line } from 'react-chartjs-2';

import { buildTradesChartData } from '@/features/building/chartData';
import { formatCount, formatPricePerArea } from '@/features/building/format';
import { readThemeColor } from '@/lib/chart/chartTheme';
import type { InsightTrades } from '@/types/insight';

import '@/lib/chart/chartSetup';

interface TradesChartProps {
  trades: InsightTrades;
}

const chartHeightPx = 160;

export function TradesChart({ trades }: TradesChartProps) {
  const { labels, values, counts } = buildTradesChartData(trades);
  const lineColor = readThemeColor('--color-primary');

  return (
    <div style={{ height: chartHeightPx }}>
      <Line
        data={{
          labels,
          datasets: [
            {
              data: values,
              borderColor: lineColor,
              backgroundColor: lineColor,
              spanGaps: false,
              pointRadius: 2,
              tension: 0,
            },
          ],
        }}
        options={{
          maintainAspectRatio: false,
          animation: false,
          plugins: {
            tooltip: {
              callbacks: {
                label: (context) => {
                  const raw = context.raw;
                  if (typeof raw !== 'number') return '거래 없음';
                  return `${formatPricePerArea(raw)} · 거래 ${formatCount(counts[context.dataIndex])}`;
                },
              },
            },
          },
          scales: {
            x: { type: 'category', ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 4 } },
            y: { type: 'linear', title: { display: true, text: '만원/㎡' } },
          },
        }}
      />
    </div>
  );
}
