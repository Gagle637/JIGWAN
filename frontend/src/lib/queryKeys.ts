export const insightQueryKeyAllPrefix = ['insight'] as const;

export function insightQueryKeyPrefix(buildingId: number) {
  return [...insightQueryKeyAllPrefix, buildingId] as const;
}

export const meBuildingsQueryKeyPrefix = ['meBuildings'] as const;

export const favoriteFoldersQueryKeyPrefix = ['favoriteFolders'] as const;

export function matchesQueryKeyPrefix(queryKey: readonly unknown[], prefix: readonly unknown[]): boolean {
  return prefix.every((part, index) => queryKey[index] === part);
}
