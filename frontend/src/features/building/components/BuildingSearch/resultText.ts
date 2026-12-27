import { appendDongName, isMainBuildingDongName } from '@/features/building/dongName';
import { formatArea, formatFloors } from '@/features/building/format';
import type { BuildingSearchResult, BuildingSearchResultBuilding } from '@/types/building';

export function buildingSelectionLabel(
  result: BuildingSearchResult,
  building: BuildingSearchResultBuilding,
): string {
  const base = result.name ?? result.address ?? '이름 없음';
  return appendDongName(base, building.dong_name);
}

export function resultTitle(result: BuildingSearchResult): string {
  if (result.building_count > 1) return result.name ?? result.address ?? '이름 없음';
  if (!result.name) return result.address ?? '이름 없음';
  return buildingSelectionLabel(result, result.buildings[0]);
}

export function resultSubtitle(result: BuildingSearchResult): string | null {
  if (result.building_count > 1) return result.name ? result.address : null;
  if (result.name) return result.address;
  const building = result.buildings[0];
  const dongName = building.dong_name && !isMainBuildingDongName(building.dong_name) ? building.dong_name : null;
  const parts = [dongName, building.use_name, building.floors_above !== null ? formatFloors(building.floors_above) : null];
  const filtered = parts.filter((part): part is string => part !== null && part !== '');
  return filtered.length > 0 ? filtered.join(' · ') : null;
}

export function buildingRowTitle(building: BuildingSearchResultBuilding): string {
  return building.dong_name ?? building.use_name ?? '이름 없는 건물';
}

export function buildingRowSubtitle(building: BuildingSearchResultBuilding): string | null {
  const titleUsedDongName = building.dong_name !== null;
  const parts = [
    titleUsedDongName && building.use_name ? building.use_name : null,
    building.floors_above !== null ? formatFloors(building.floors_above) : null,
    building.total_floor_area_m2 !== null ? `연면적 ${formatArea(building.total_floor_area_m2)}` : null,
  ];
  const filtered = parts.filter((part): part is string => part !== null && part !== '');
  return filtered.length > 0 ? filtered.join(' · ') : null;
}
