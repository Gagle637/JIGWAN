export interface BuildingSearchResult {
  id: number;
  pnu: string;
  name: string | null;
  address: string | null;
  center: { lon: number; lat: number };
}

export interface BuildingSearchResponse {
  results: BuildingSearchResult[];
}
