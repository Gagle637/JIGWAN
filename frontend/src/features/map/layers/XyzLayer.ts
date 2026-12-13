import TileLayer from 'ol/layer/Tile';
import XYZ from 'ol/source/XYZ';

interface XyzLayerOptions {
  url: string;
  attributions?: string;
  zIndex?: number;
  minZoom?: number;
  maxZoom?: number;
  opacity?: number;
  className?: string;
  slug: string;
}

export class XyzLayer extends TileLayer {
  constructor({ url, attributions, zIndex, minZoom, maxZoom, opacity, className, slug }: XyzLayerOptions) {
    super({
      source: new XYZ({ url, attributions }),
      zIndex,
      minZoom,
      maxZoom,
      opacity,
      className,
      properties: { slug },
    });
  }
}
