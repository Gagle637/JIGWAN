import { Line } from 'react-chartjs-2';

import { buildGreenSeriesChartData } from '@/features/building/chartData';
import { readThemeColor } from '@/lib/chart/chartTheme';
import type { InsightGreenSeriesItem } from '@/types/insight';

import '@/lib/chart/chartSetup';

interface GreenSeriesChartProps {
  series: InsightGreenSeriesItem[];
}

const chartHeightPx = 160;

export function GreenSeriesChart({ series }: GreenSeriesChartProps) {
  const { labels, values, yearTicks, tooltipTitles } = buildGreenSeriesChartData(series);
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
            tooltip: { callbacks: { title: (items) => tooltipTitles[items[0].dataIndex] } },
          },
          scales: {
            x: {
              type: 'category',
              ticks: { maxRotation: 0, autoSkip: false, callback: (_value, index) => yearTicks[index] ?? '' },
            },
            y: { type: 'linear', title: { display: true, text: '%' } },
          },
        }}
      />
    </div>
  );
}
