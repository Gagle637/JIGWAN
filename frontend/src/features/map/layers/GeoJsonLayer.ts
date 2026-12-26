import Feature from 'ol/Feature';
import type { GeoJSONGeometry } from 'ol/format/GeoJSON';
import VectorLayer from 'ol/layer/Vector';
import VectorSource from 'ol/source/Vector';
import type Style from 'ol/style/Style';

import { geoJsonFormat } from './geoJsonFormat';

interface GeoJsonLayerOptions {
  zIndex?: number;
  style?: Style | Style[];
}

export class GeoJsonLayer extends VectorLayer {
  constructor(options: GeoJsonLayerOptions = {}) {
    super({
      source: new VectorSource(),
      zIndex: options.zIndex,
      style: options.style,
    });
  }

  setGeoJson(geometries: GeoJSONGeometry[], attributions?: string): void {
    const source = this.getSource();
    source?.clear();
    const features = geometries.flatMap((geometry) => {
      const readGeometry = geoJsonFormat.readGeometry(geometry, {
        dataProjection: 'EPSG:4326',
        featureProjection: 'EPSG:3857',
      });
      return readGeometry ? [new Feature({ geometry: readGeometry })] : [];
    });
    source?.addFeatures(features);
    // 레이어가 보이는 상태만으로도 OL이 출처를 표시해, 그려진 도형이 없을 때도 출처가 남는다 —
    // 실제로 그려진 것이 있을 때만 출처를 알린다.
    source?.setAttributions(features.length > 0 ? attributions : undefined);
  }
}
