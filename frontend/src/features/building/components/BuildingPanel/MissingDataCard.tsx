import { Card } from '@/components/ui/Card';
import type { SectionMessage } from '@/features/building/missingReasonText';

interface MissingDataCardProps {
  title: string;
  sectionMessage: SectionMessage | null;
}

export function MissingDataCard({ title, sectionMessage }: MissingDataCardProps) {
  return (
    <Card title={title}>
      <p className="text-sm font-semibold text-foreground">
        {sectionMessage?.title ?? '데이터 없음'}
      </p>
      <p className="mt-1 text-sm text-foreground-muted">
        {sectionMessage?.message ?? '데이터를 불러올 수 없어요.'}
      </p>
    </Card>
  );
}
