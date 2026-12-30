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
  name: string | null;
  dong_name: string | null;
  address: string | null;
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

export interface FavoriteFolderNode {
  id: number;
  name: string;
  color: string | null;
  is_hidden: boolean;
  building_count: number;
  children: FavoriteFolderNode[];
}

export interface UnfiledFolderNode {
  id: null;
  name: string;
  building_count: number;
  children: FavoriteFolderNode[];
}

export type FolderTreeNode = FavoriteFolderNode | UnfiledFolderNode;
