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
import { withAlpha } from './mapStyle';
import { mapTokens } from './mapTokens';
import { memoIconStyle } from './memoIcon';

interface MyBuildingsLayerOptions {
  zIndex?: number;
  minZoom?: number;
  labelMaxResolution: number;
}

const fillAlpha = 0.5;
const favoriteStrokeWidth = 3;
const markStrokeWidth = 1.5;
// 백색처럼 밝은 색은 바탕과 구분이 안 돼서, 먹(mapTokens.mine) 테두리를 바깥에 한 번 더
// 둘러 어떤 색이든 건물 윤곽이 보이게 한다.
const outlineExtraWidth = 2;
const labelOffsetYWithMemo = 22;
// index.css --font-sans과 같아야 함(OL Text는 캔버스라 var()를 못 읽음).
const labelFont = '500 12px "Pretendard Variable", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif';

function markerGeometry(feature: FeatureLike) {
  const geometry = feature.getGeometry();
  return geometry instanceof Polygon ? geometry.getInteriorPoint() : undefined;
}

function buildPolygonStyles(color: string | null, isFavorite: boolean): Style[] {
  const mainColor = color ?? mapTokens.mine;
  const strokeWidth = isFavorite ? favoriteStrokeWidth : markStrokeWidth;
  return [
    new Style({ stroke: new Stroke({ color: mapTokens.mine, width: strokeWidth + outlineExtraWidth }) }),
    new Style({
      fill: new Fill({ color: withAlpha(mainColor, fillAlpha) }),
      stroke: new Stroke({ color: mainColor, width: strokeWidth }),
    }),
  ];
}

function buildLabelStyle(text: string, hasMemo: boolean): Style {
  return new Style({
    geometry: markerGeometry,
    text: new Text({
      text,
      font: labelFont,
      fill: new Fill({ color: mapTokens.mine }),
      stroke: new Stroke({ color: mapTokens.radiusHalo, width: 2 }),
      overflow: true,
      // 메모 아이콘과 같은 지점(interior point)에 놓이면 declutter가 겹친 것으로 보고 둘 중
      // 하나를 숨긴다 — 라벨을 아래로 내려 아이콘과 겹치지 않게 한다.
      offsetY: hasMemo ? labelOffsetYWithMemo : 0,
    }),
  });
}

function buildMyBuildingStyle(feature: FeatureLike, resolution: number, labelMaxResolution: number): Style[] {
  if (!(feature.getGeometry() instanceof Polygon)) return [];

  const isFavorite = Boolean(feature.get('is_favorite'));
  const color: string | null = feature.get('color');
  const label: string | null = feature.get('label');
  const hasMemo = Boolean(feature.get('has_memo'));

  const styles = buildPolygonStyles(color, isFavorite);

  // 건물이 이미 색으로 칠해져 있어 사용자가 직접 단 라벨만 보여준다(색 이름·기본 문구는 중복).
  if (label && resolution <= labelMaxResolution) {
    styles.push(buildLabelStyle(label, hasMemo));
  }

  if (hasMemo) {
    styles.push(new Style({ image: memoIconStyle, geometry: markerGeometry }));
  }

  return styles;
}

export class MyBuildingsLayer extends VectorLayer {
  constructor(options: MyBuildingsLayerOptions) {
    const { labelMaxResolution } = options;
    super({
      source: new VectorSource(),
      zIndex: options.zIndex,
      minZoom: options.minZoom,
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
