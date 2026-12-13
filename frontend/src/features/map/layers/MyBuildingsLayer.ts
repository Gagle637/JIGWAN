import type { FeatureLike } from 'ol/Feature';
import Polygon from 'ol/geom/Polygon';
import VectorLayer from 'ol/layer/Vector';
import VectorSource from 'ol/source/Vector';
import Fill from 'ol/style/Fill';
import Icon from 'ol/style/Icon';
import Stroke from 'ol/style/Stroke';
import Style from 'ol/style/Style';
import Text from 'ol/style/Text';

import { favoriteColorName } from '@/lib/favoriteColors';
import type { MyBuildingFeatureCollection } from '@/types/favorite';

import { geoJsonFormat } from './geoJsonFormat';
import { mapTokens } from './mapTokens';
import { memoIconStyle } from './memoIcon';

interface MyBuildingsLayerOptions {
  zIndex?: number;
  labelMaxResolution: number;
}

const favoriteCoreRadius = 8;
const mineCoreRadius = 7;
const labelOffsetYWithMemo = 22;
const labelOffsetY = 14;
// index.css --font-sans과 같아야 함(OL Text는 캔버스라 var()를 못 읽음).
const labelFont = '500 12px "Pretendard Variable", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif';

const favoriteMarkerIcons = new Map<string, Icon>();
let mineMarkerIcon: Icon | undefined;

function markerGeometry(feature: FeatureLike) {
  const geometry = feature.getGeometry();
  return geometry instanceof Polygon ? geometry.getInteriorPoint() : undefined;
}

function drawRing(ctx: CanvasRenderingContext2D, center: number, radius: number, color: string): void {
  ctx.beginPath();
  ctx.arc(center, center, radius, 0, Math.PI * 2);
  ctx.fillStyle = color;
  ctx.fill();
}

// .jg-fav-pin(design/components/bundle.css)의 box-shadow 쌓기(먹 1px 바깥선 + 밝은 2px 헤일로 +
// 색 채움)를 캔버스 하나에 미리 그려 둔다. OL Style 배열로 원 3개를 겹쳐 그리면 같은 지점에
// declutterMode를 쓴 이미지 스타일이 여러 개일 때 OL이 안쪽 원을 지워 버리는 현상을 실제로
// 확인해서, 피처당 이미지 스타일을 하나로 줄이는 이 방식으로 바꿨다.
function buildMarkerCanvas(coreRadius: number, color: string | null): HTMLCanvasElement {
  const outerRadius = coreRadius + (color ? 3 : 2);
  const size = outerRadius * 2;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    return canvas;
  }
  const center = size / 2;
  if (color) {
    drawRing(ctx, center, coreRadius + 3, mapTokens.mine);
    drawRing(ctx, center, coreRadius + 2, mapTokens.radiusHalo);
    drawRing(ctx, center, coreRadius, color);
  } else {
    drawRing(ctx, center, coreRadius + 2, mapTokens.radiusHalo);
    drawRing(ctx, center, coreRadius, mapTokens.mine);
  }
  return canvas;
}

function getFavoriteMarkerIcon(color: string): Icon {
  let icon = favoriteMarkerIcons.get(color);
  if (!icon) {
    icon = new Icon({ img: buildMarkerCanvas(favoriteCoreRadius, color), declutterMode: 'obstacle' });
    favoriteMarkerIcons.set(color, icon);
  }
  return icon;
}

function getMineMarkerIcon(): Icon {
  mineMarkerIcon ??= new Icon({ img: buildMarkerCanvas(mineCoreRadius, null), declutterMode: 'obstacle' });
  return mineMarkerIcon;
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
      offsetY: hasMemo ? labelOffsetYWithMemo : labelOffsetY,
    }),
  });
}

function buildMyBuildingStyle(feature: FeatureLike, resolution: number, labelMaxResolution: number): Style[] {
  const isFavorite = Boolean(feature.get('is_favorite'));
  const color: string | null = feature.get('color');
  const label: string | null = feature.get('label');
  const hasMemo = Boolean(feature.get('has_memo'));

  const markerIcon = color ? getFavoriteMarkerIcon(color) : getMineMarkerIcon();
  const styles = [new Style({ geometry: markerGeometry, image: markerIcon })];

  // 라벨 우선순위: 사용자가 직접 단 라벨 > 즐겨찾기 색 이름 > "내 건물"(색 없는 표시만).
  const captionText = label ?? (color ? favoriteColorName(color) : undefined) ?? (isFavorite ? undefined : '내 건물');
  if (captionText && resolution <= labelMaxResolution) {
    styles.push(buildLabelStyle(captionText, hasMemo));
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
