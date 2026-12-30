export function isMainBuildingDongName(dongName: string): boolean {
  return dongName.startsWith('주건축물');
}

function shouldAppendDongName(name: string, dongName: string): boolean {
  if (isMainBuildingDongName(dongName)) return false;
  const nospaceName = name.replace(/\s+/g, '');
  const nospaceDong = dongName.replace(/\s+/g, '');
  return !nospaceName.endsWith(nospaceDong);
}

export function dongNameSuffix(base: string, dongName: string | null): string | null {
  return dongName && shouldAppendDongName(base, dongName) ? dongName : null;
}

export function appendDongName(base: string, dongName: string | null): string {
  const suffix = dongNameSuffix(base, dongName);
  return suffix ? `${base} ${suffix}` : base;
}
