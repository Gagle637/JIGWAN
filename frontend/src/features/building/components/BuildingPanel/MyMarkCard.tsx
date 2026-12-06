import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { mergeMark } from '@/features/building/mergeMark';
import { useDeleteMarkMutation, useSaveMarkMutation } from '@/features/building/queries';
import { cn } from '@/lib/cn';
import { favoritePaletteColors } from '@/lib/favoriteColors';
import { buildLoginPath } from '@/lib/loginRedirect';
import type { Mark } from '@/types/favorite';
import type { Insight, InsightMy } from '@/types/insight';

interface MyMarkCardProps {
  insight: Insight;
}

interface MyMarkCardFieldsProps {
  buildingId: number;
  my: InsightMy;
}

const labelMaxLength = 20;
const memoMaxLength = 2000;

function toNullableTrimmed(value: string): string | null {
  const trimmed = value.trim();
  return trimmed === '' ? null : trimmed;
}

function MyMarkCardFields({ buildingId, my }: MyMarkCardFieldsProps) {
  const saveMutation = useSaveMarkMutation(buildingId);
  const deleteMutation = useDeleteMarkMutation(buildingId);
  const [labelDraft, setLabelDraft] = useState(my.label ?? '');
  const [memoDraft, setMemoDraft] = useState(my.memo ?? '');
  const [clearConfirming, setClearConfirming] = useState(false);

  const isSaving = saveMutation.isPending || deleteMutation.isPending;
  const hasError = saveMutation.isError || deleteMutation.isError;

  function saveMark(patch: Partial<Mark>) {
    setClearConfirming(false);
    saveMutation.mutate(mergeMark(my, patch));
  }

  function handleSaveLabelMemo() {
    saveMark({ label: toNullableTrimmed(labelDraft), memo: toNullableTrimmed(memoDraft) });
  }

  function handleClearAll() {
    if (!clearConfirming) {
      setClearConfirming(true);
      return;
    }
    setClearConfirming(false);
    deleteMutation.mutate(undefined, {
      onSuccess: () => {
        setLabelDraft('');
        setMemoDraft('');
      },
    });
  }

  return (
    <Card title="내 표시">
      {hasError && <p className="text-sm text-danger">저장하지 못했어요. 잠시 후 다시 시도해주세요.</p>}

      <label className="flex items-center gap-2 text-sm text-foreground">
        <input
          type="checkbox"
          checked={my.is_favorite}
          disabled={isSaving}
          onChange={() => saveMark({ is_favorite: !my.is_favorite })}
        />
        즐겨찾기
      </label>

      <div className="mt-2 flex flex-wrap gap-2">
        {favoritePaletteColors.map((color) => (
          <button
            key={color}
            type="button"
            aria-label={color}
            disabled={isSaving}
            onClick={() => saveMark({ color })}
            className={cn(
              'h-6 w-6 rounded-full border-2',
              my.color === color ? 'border-foreground' : 'border-transparent',
            )}
            style={{ backgroundColor: color }}
          />
        ))}
        <button
          type="button"
          disabled={isSaving}
          onClick={() => saveMark({ color: null })}
          className={cn(
            'h-6 rounded-full border-2 bg-surface-muted px-2 text-[10px] text-foreground-muted',
            my.color === null ? 'border-foreground' : 'border-transparent',
          )}
        >
          없음
        </button>
      </div>

      <div className="mt-3">
        <label className="mb-1 block text-sm text-foreground-muted" htmlFor="my-mark-label">
          라벨
        </label>
        <Input
          id="my-mark-label"
          className="w-full"
          value={labelDraft}
          maxLength={labelMaxLength}
          disabled={isSaving}
          onChange={(event) => setLabelDraft(event.target.value)}
        />
      </div>

      <div className="mt-2">
        <label className="mb-1 block text-sm text-foreground-muted" htmlFor="my-mark-memo">
          메모
        </label>
        <textarea
          id="my-mark-memo"
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-foreground-muted focus:outline-none focus:ring-2 focus:ring-primary"
          rows={3}
          value={memoDraft}
          maxLength={memoMaxLength}
          disabled={isSaving}
          onChange={(event) => setMemoDraft(event.target.value)}
        />
      </div>

      <Button className="mt-2 w-full" size="sm" disabled={isSaving} onClick={handleSaveLabelMemo}>
        저장
      </Button>

      <Button
        variant="ghost"
        size="sm"
        className={cn('mt-2 w-full', clearConfirming && 'text-danger')}
        disabled={isSaving}
        onClick={handleClearAll}
      >
        {clearConfirming ? '정말 지울까요?' : '표시 모두 지우기'}
      </Button>
    </Card>
  );
}

export function MyMarkCard({ insight }: MyMarkCardProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();

  if (!isAuthenticated || !insight.my) {
    return (
      <Card title="내 표시">
        <p className="text-sm text-foreground-muted">즐겨찾기·메모를 쓰려면 로그인이 필요해요.</p>
        <Link to={buildLoginPath(location)} className="mt-2 inline-block text-sm text-primary underline">
          로그인
        </Link>
      </Card>
    );
  }

  return <MyMarkCardFields buildingId={insight.building.id} my={insight.my} />;
}
