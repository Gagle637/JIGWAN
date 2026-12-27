export interface BuildingSearchResultBuilding {
  id: number;
  dong_name: string | null;
  use_name: string | null;
  floors_above: number | null;
  total_floor_area_m2: number | null;
}

export interface BuildingSearchResult {
  id: number;
  pnu: string;
  name: string | null;
  address: string | null;
  center: { lon: number; lat: number };
  building_count: number;
  buildings: BuildingSearchResultBuilding[];
}

export interface BuildingSearchResponse {
  results: BuildingSearchResult[];
}
