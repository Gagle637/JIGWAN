import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { useIsAuthenticated } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { ColorSwatchPicker } from '@/components/ui/ColorSwatchPicker';
import { InfoSection } from '@/components/ui/InfoSection';
import { Input } from '@/components/ui/Input';
import { Confirm } from '@/components/ui/popup/Confirm';
import { Textarea } from '@/components/ui/Textarea';
import { mergeMark } from '@/features/building/mergeMark';
import { useDeleteMarkMutation, useSaveMarkMutation } from '@/features/building/queries';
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

function markErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return '저장하지 못했어요. 잠시 후 다시 시도해주세요.';
}

function MyMarkCardFields({ buildingId, my }: MyMarkCardFieldsProps) {
  const saveMutation = useSaveMarkMutation(buildingId);
  const deleteMutation = useDeleteMarkMutation(buildingId);
  const [labelDraft, setLabelDraft] = useState(my.label ?? '');
  const [memoDraft, setMemoDraft] = useState(my.memo ?? '');
  const [clearConfirming, setClearConfirming] = useState(false);

  const isSaving = saveMutation.isPending || deleteMutation.isPending;
  const activeError = saveMutation.error ?? deleteMutation.error;

  function saveMark(patch: Partial<Mark>) {
    saveMutation.mutate(mergeMark(my, patch));
  }

  function handleSaveLabelMemo() {
    saveMark({ label: toNullableTrimmed(labelDraft), memo: toNullableTrimmed(memoDraft) });
  }

  function handleClearAll() {
    deleteMutation.mutate(undefined, {
      onSuccess: () => {
        setLabelDraft('');
        setMemoDraft('');
        setClearConfirming(false);
      },
    });
  }

  return (
    <InfoSection title="내 표시">
      {activeError && <p className="text-sm text-danger">{markErrorMessage(activeError)}</p>}

      <label className="flex items-center gap-2 text-sm text-foreground">
        <input
          type="checkbox"
          checked={my.is_favorite}
          disabled={isSaving}
          onChange={() => saveMark({ is_favorite: !my.is_favorite })}
        />
        즐겨찾기
      </label>

      <div className="mt-2">
        <ColorSwatchPicker
          colors={favoritePaletteColors}
          value={my.color}
          disabled={isSaving}
          onChange={(color) => saveMark({ color })}
        />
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
        <Textarea
          id="my-mark-memo"
          className="w-full"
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
        className="mt-2 w-full"
        disabled={isSaving}
        onClick={() => setClearConfirming(true)}
      >
        표시 모두 지우기
      </Button>
      <Confirm
        open={clearConfirming}
        onConfirm={handleClearAll}
        onCancel={() => {
          setClearConfirming(false);
          deleteMutation.reset();
        }}
        title="표시를 모두 지울까요?"
        description="즐겨찾기·색·라벨·메모가 모두 지워져요."
        confirmLabel="지우기"
        variant="danger"
        pending={deleteMutation.isPending}
        error={deleteMutation.isError ? markErrorMessage(deleteMutation.error) : null}
      />
    </InfoSection>
  );
}

export function MyMarkCard({ insight }: MyMarkCardProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();

  if (!isAuthenticated || !insight.my) {
    return (
      <InfoSection title="내 표시">
        <p className="text-sm text-foreground-muted">즐겨찾기·메모를 쓰려면 로그인이 필요해요.</p>
        <Link to={buildLoginPath(location)} className="mt-2 inline-block text-sm text-primary underline">
          로그인
        </Link>
      </InfoSection>
    );
  }

  return <MyMarkCardFields buildingId={insight.building.id} my={insight.my} />;
}
