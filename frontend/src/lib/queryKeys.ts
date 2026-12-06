export const insightQueryKeyAllPrefix = ['insight'] as const;

export function insightQueryKeyPrefix(buildingId: number) {
  return [...insightQueryKeyAllPrefix, buildingId] as const;
}

export const meBuildingsQueryKeyPrefix = ['meBuildings'] as const;

export const favoriteFoldersQueryKeyPrefix = ['favoriteFolders'] as const;

export const reportListQueryKeyPrefix = ['reportList'] as const;

export function reportListQueryKey(buildingId: number) {
  return [...reportListQueryKeyPrefix, buildingId] as const;
}

export const reportDetailQueryKeyPrefix = ['reportDetail'] as const;

export function reportDetailQueryKey(reportId: number) {
  return [...reportDetailQueryKeyPrefix, reportId] as const;
}

export const meReportsGeneratingQueryKey = ['meReportsGenerating'] as const;

export function matchesQueryKeyPrefix(queryKey: readonly unknown[], prefix: readonly unknown[]): boolean {
  return prefix.every((part, index) => queryKey[index] === part);
}
