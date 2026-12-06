import type { Polygon } from 'geojson';

export interface Mark {
  is_favorite: boolean;
  folder_id: number | null;
  color: string | null;
  label: string | null;
  memo: string | null;
}

export interface MyBuildingFeatureProperties {
  building_id: number;
  is_favorite: boolean;
  color: string | null;
  label: string | null;
  has_memo: boolean;
  folder_id: number | null;
}

export interface MyBuildingFeature {
  type: 'Feature';
  geometry: Polygon;
  properties: MyBuildingFeatureProperties;
}

export interface MyBuildingFeatureCollection {
  type: 'FeatureCollection';
  features: MyBuildingFeature[];
}
