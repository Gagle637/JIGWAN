import type Feature from 'ol/Feature';
import type { FeatureLike } from 'ol/Feature';
import Polygon from 'ol/geom/Polygon';
import VectorLayer from 'ol/layer/Vector';
import Cluster from 'ol/source/Cluster';
import type VectorSource from 'ol/source/Vector';
import CircleStyle from 'ol/style/Circle';
import Fill from 'ol/style/Fill';
import Stroke from 'ol/style/Stroke';
import Style from 'ol/style/Style';
import Text from 'ol/style/Text';

import { mapTokens } from './mapTokens';

interface MyBuildingsClusterLayerOptions {
  source: VectorSource | null;
  zIndex?: number;
  maxZoom?: number;
}

const clusterDistance = 40;
const clusterRadius = 14;
const singleMarkRadius = 6;
const haloWidth = 2;
// index.css --font-sans과 같아야 함(OL Text는 캔버스라 var()를 못 읽음).
const countFont = '600 12px "Pretendard Variable", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif';

function clusterGeometryFunction(feature: Feature) {
  const geometry = feature.getGeometry();
  return geometry instanceof Polygon ? geometry.getInteriorPoint() : null;
}

function buildClusterStyle(feature: FeatureLike): Style {
  const clusteredFeatures: Feature[] = feature.get('features') ?? [];
  const count = clusteredFeatures.length;
  const isCluster = count > 1;

  const style = new Style({
    image: new CircleStyle({
      radius: isCluster ? clusterRadius : singleMarkRadius,
      fill: new Fill({ color: mapTokens.mine }),
      stroke: new Stroke({ color: mapTokens.radiusHalo, width: haloWidth }),
    }),
  });

  if (isCluster) {
    style.setText(
      new Text({ text: String(count), font: countFont, fill: new Fill({ color: mapTokens.radiusHalo }) }),
    );
  }

  return style;
}

export class MyBuildingsClusterLayer extends VectorLayer {
  constructor(options: MyBuildingsClusterLayerOptions) {
    super({
      source: new Cluster({
        source: options.source ?? undefined,
        distance: clusterDistance,
        geometryFunction: clusterGeometryFunction,
      }),
      zIndex: options.zIndex,
      maxZoom: options.maxZoom,
      style: buildClusterStyle,
    });
  }
}
