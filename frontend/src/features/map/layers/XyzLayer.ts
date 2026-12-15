import TileLayer from 'ol/layer/Tile';
import XYZ from 'ol/source/XYZ';

interface XyzLayerOptions {
  url: string;
  attributions?: string;
  zIndex?: number;
  minZoom?: number;
  maxZoom?: number;
  // 레이어 자체의 maxZoom(그 줌을 넘으면 레이어를 통째로 숨김)과 달리, 이건 타일 요청 상한
  // (OL 소스 maxZoom)이다 — 그 줌보다 확대하면 레이어는 그대로 두고 마지막 유효 줌의 타일을
  // 늘려 보여준다.
  sourceMaxZoom?: number;
  opacity?: number;
  className?: string;
  slug: string;
}

export class XyzLayer extends TileLayer {
  constructor({ url, attributions, zIndex, minZoom, maxZoom, sourceMaxZoom, opacity, className, slug }: XyzLayerOptions) {
    super({
      source: new XYZ({ url, attributions, maxZoom: sourceMaxZoom }),
      zIndex,
      minZoom,
      maxZoom,
      opacity,
      className,
      properties: { slug },
    });
  }
}
