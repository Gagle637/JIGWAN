import type { MapLayerRegion, MapLayerRegionCompare } from '@/types/layer';

export function getRegionTimeline(region: MapLayerRegion): MapLayerRegionCompare[] {
  const [latestYearStr, latestSeason] = region.season.split('-');
  const latestItem: MapLayerRegionCompare = {
    year: Number(latestYearStr),
    season: latestSeason,
    tile_url: region.tile_url,
    attribution: region.attribution,
  };
  return [...region.compare, latestItem].sort((a, b) => a.year - b.year);
}
