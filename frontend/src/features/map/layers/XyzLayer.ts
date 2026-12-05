import TileLayer from 'ol/layer/Tile';
import XYZ from 'ol/source/XYZ';

interface XyzLayerOptions {
  url: string;
  attributions?: string;
  zIndex?: number;
  minZoom?: number;
  maxZoom?: number;
  opacity?: number;
  slug: string;
}

export class XyzLayer extends TileLayer {
  constructor({ url, attributions, zIndex, minZoom, maxZoom, opacity, slug }: XyzLayerOptions) {
    super({
      source: new XYZ({ url, attributions }),
      zIndex,
      minZoom,
      maxZoom,
      opacity,
      properties: { slug },
    });
  }
}
