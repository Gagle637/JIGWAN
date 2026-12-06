import type { FeatureLike } from 'ol/Feature';
import Polygon from 'ol/geom/Polygon';
import VectorLayer from 'ol/layer/Vector';
import VectorSource from 'ol/source/Vector';
import Fill from 'ol/style/Fill';
import Stroke from 'ol/style/Stroke';
import Style from 'ol/style/Style';
import Text from 'ol/style/Text';

import type { MyBuildingFeatureCollection } from '@/types/favorite';

import { geoJsonFormat } from './geoJsonFormat';
import { memoIconStyle } from './memoIcon';

interface MyBuildingsLayerOptions {
  zIndex?: number;
  labelMaxResolution: number;
}

const fillAlpha = 0.5;
const favoriteStrokeWidth = 3;
const markStrokeWidth = 1.5;
const labelOffsetYWithMemo = 22;

function withAlpha(hexColor: string, alpha: number): string {
  const r = parseInt(hexColor.slice(1, 3), 16);
  const g = parseInt(hexColor.slice(3, 5), 16);
  const b = parseInt(hexColor.slice(5, 7), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function buildMyBuildingStyle(feature: FeatureLike, resolution: number, labelMaxResolution: number): Style[] {
  const isFavorite = Boolean(feature.get('is_favorite'));
  const color: string | null = feature.get('color');
  const label: string | null = feature.get('label');
  const hasMemo = Boolean(feature.get('has_memo'));

  const styles: Style[] = [];

  if (color) {
    styles.push(
      new Style({
        fill: new Fill({ color: withAlpha(color, fillAlpha) }),
        stroke: new Stroke({ color, width: isFavorite ? favoriteStrokeWidth : markStrokeWidth }),
      }),
    );
  }

  if (label && resolution <= labelMaxResolution) {
    styles.push(
      new Style({
        text: new Text({
          text: label,
          font: '12px sans-serif',
          fill: new Fill({ color: '#0f172a' }),
          stroke: new Stroke({ color: '#ffffff', width: 2 }),
          overflow: true,
          // 메모 아이콘과 같은 지점(interior point)에 놓이면 declutter가 겹친 것으로 보고
          // 둘 중 하나를 숨긴다 — 라벨을 아래로 내려 아이콘과 겹치지 않게 한다.
          offsetY: hasMemo ? labelOffsetYWithMemo : 0,
        }),
      }),
    );
  }

  if (hasMemo) {
    styles.push(
      new Style({
        image: memoIconStyle,
        geometry: (f) => {
          const geometry = f.getGeometry();
          return geometry instanceof Polygon ? geometry.getInteriorPoint() : undefined;
        },
      }),
    );
  }

  return styles;
}

export class MyBuildingsLayer extends VectorLayer {
  constructor(options: MyBuildingsLayerOptions) {
    const { labelMaxResolution } = options;
    super({
      source: new VectorSource(),
      zIndex: options.zIndex,
      declutter: true,
      style: (feature, resolution) => buildMyBuildingStyle(feature, resolution, labelMaxResolution),
    });
  }

  setFeatureCollection(featureCollection: MyBuildingFeatureCollection): void {
    const source = this.getSource();
    source?.clear();
    const features = geoJsonFormat.readFeatures(featureCollection, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    });
    source?.addFeatures(features);
  }
}
