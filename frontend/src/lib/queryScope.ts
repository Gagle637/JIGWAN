export const userScopedQueryMeta = { scope: 'user' } as const;

export function isUserScopedQuery(meta: Record<string, unknown> | undefined): boolean {
  return meta?.scope === 'user';
}
