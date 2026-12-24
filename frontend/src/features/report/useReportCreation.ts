import { useState } from 'react';

import { useCreateReportMutation, useReportListQuery } from '@/features/report/queries';
import type { Radius } from '@/types/insight';

export function useReportCreation(
  buildingId: number | null,
  radius: Radius,
  isAuthenticated: boolean,
  onOpenReport: (reportId: number) => void,
) {
  const effectiveBuildingId = buildingId ?? 0;
  const { data: list } = useReportListQuery(effectiveBuildingId, isAuthenticated && buildingId !== null);
  const createMutation = useCreateReportMutation(effectiveBuildingId);
  const [prompt, setPrompt] = useState('');

  const hasGenerating = list?.some((item) => item.status === 'generating') ?? false;
  const isLocked = createMutation.isPending || hasGenerating;

  function handleCreateTemplate() {
    createMutation.mutate(
      { radius_m: radius, report_type: 'template' },
      { onSuccess: (data) => onOpenReport(data.report_id) },
    );
  }

  function handleCreateCustom() {
    const trimmed = prompt.trim();
    if (!trimmed) return;
    createMutation.mutate(
      { radius_m: radius, report_type: 'custom', prompt: trimmed },
      {
        onSuccess: (data) => {
          setPrompt('');
          onOpenReport(data.report_id);
        },
      },
    );
  }

  return {
    list,
    createMutation,
    prompt,
    setPrompt,
    hasGenerating,
    isLocked,
    handleCreateTemplate,
    handleCreateCustom,
  };
}
