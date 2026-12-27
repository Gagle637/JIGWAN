import { faStar } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { Tabs } from '@/components/ui/Tabs';
import { appendDongName } from '@/features/building/dongName';
import { mergeMark } from '@/features/building/mergeMark';
import { useSaveMarkMutation } from '@/features/building/queries';
import { cn } from '@/lib/cn';
import { buildLoginPath } from '@/lib/loginRedirect';
import type { Insight, Radius } from '@/types/insight';

interface PanelHeadProps {
  insight: Insight;
  radius: Radius;
  onRadiusChange: (radius: Radius) => void;
  nameSize?: 'display' | 'title-lg';
}

const radiusTabs = [
  { value: 500 as const, label: '500m' },
  { value: 1000 as const, label: '1km' },
];

function addressLine(insight: Insight): string | null {
  const parts: string[] = [];
  if (insight.building.address) parts.push(insight.building.address);
  if (insight.building.use_type) parts.push(insight.building.use_type);
  if (insight.spec?.approval_date) parts.push(`${insight.spec.approval_date.slice(0, 4)}년 준공`);
  return parts.length > 0 ? parts.join(' · ') : null;
}

function FavoriteButton({ insight }: { insight: Insight }) {
  const location = useLocation();
  const isAuthenticated = useIsAuthenticated();
  const saveMutation = useSaveMarkMutation(insight.building.id);
  const my = insight.my;

  if (!isAuthenticated || !my) {
    return (
      <Link to={buildLoginPath(location)} className="text-label text-primary underline">
        즐겨찾기하려면 로그인
      </Link>
    );
  }

  return (
    <Button
      variant={my.is_favorite ? 'primary' : 'secondary'}
      size="sm"
      aria-pressed={my.is_favorite}
      disabled={saveMutation.isPending}
      onClick={() => saveMutation.mutate(mergeMark(my, { is_favorite: !my.is_favorite }))}
    >
      <FontAwesomeIcon icon={faStar} className="mr-1.5 h-3.5 w-3.5" />
      {my.is_favorite ? '즐겨찾기됨' : '즐겨찾기'}
    </Button>
  );
}

export function PanelHeadDetails({ insight, radius, onRadiusChange }: PanelHeadProps) {
  const address = addressLine(insight);

  return (
    <>
      {address && <p className="mt-2 text-body-sm text-foreground-muted">{address}</p>}
      <div className="mt-6 flex items-center justify-between">
        <Tabs items={radiusTabs} value={radius} onChange={onRadiusChange} aria-label="분석 반경" />
        <FavoriteButton insight={insight} />
      </div>
    </>
  );
}

export function PanelHead({ insight, radius, onRadiusChange, nameSize = 'display' }: PanelHeadProps) {
  return (
    <div>
      <h2 className={cn('break-words font-serif text-foreground', nameSize === 'display' ? 'text-display' : 'text-title-lg')}>
        {appendDongName(insight.building.name ?? insight.building.address ?? '선택한 건물', insight.building.dong_name)}
      </h2>
      <PanelHeadDetails insight={insight} radius={radius} onRadiusChange={onRadiusChange} />
    </div>
  );
}
