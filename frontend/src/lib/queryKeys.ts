export function insightQueryKeyPrefix(buildingId: number) {
  return ['insight', buildingId] as const;
}

export const meBuildingsQueryKeyPrefix = ['meBuildings'] as const;

export function matchesQueryKeyPrefix(queryKey: readonly unknown[], prefix: readonly unknown[]): boolean {
  return prefix.every((part, index) => queryKey[index] === part);
}
