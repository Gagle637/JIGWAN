import { useEffect, useRef, useState, type ReactNode } from 'react';
import Attribution from 'ol/control/Attribution';
import { defaults as defaultControls } from 'ol/control/defaults';
import Map from 'ol/Map';
import View from 'ol/View';

import { mapContext } from '@/features/map/mapContext';
import { useIsMobile } from '@/lib/useIsMobile';
import { useMapViewStore } from '@/stores/mapViewStore';

import 'ol/ol.css';

interface MapProviderProps {
  children: ReactNode;
}

export function MapProvider({ children }: MapProviderProps) {
  const targetRef = useRef<HTMLDivElement | null>(null);
  const [map, setMap] = useState<Map | null>(null);
  const isMobile = useIsMobile();

  useEffect(() => {
    if (!targetRef.current) return;

    const { center, zoom, setView } = useMapViewStore.getState();
    const instance = new Map({
      target: targetRef.current,
      view: new View({ center, zoom }),
      controls: defaultControls({ attribution: false }).extend([
        new Attribution({ collapsible: false }),
      ]),
    });

    instance.on('moveend', () => {
      const view = instance.getView();
      const nextCenter = view.getCenter();
      const nextZoom = view.getZoom();
      if (nextCenter && nextZoom !== undefined) {
        setView(nextCenter, nextZoom);
      }
    });

    setMap(instance);

    return () => {
      instance.setTarget(undefined);
      setMap(null);
    };
  }, []);

  useEffect(() => {
    if (!isMobile || !map) return undefined;
    const attributionEl = targetRef.current?.querySelector('.ol-attribution');
    if (!(attributionEl instanceof HTMLElement)) return undefined;

    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      document.documentElement.style.setProperty('--m-attribution-height', `${entry.contentRect.height}px`);
    });
    observer.observe(attributionEl);

    return () => {
      observer.disconnect();
      document.documentElement.style.removeProperty('--m-attribution-height');
    };
  }, [isMobile, map]);

  return (
    <div className="relative h-full w-full overscroll-none">
      <div ref={targetRef} className="h-full w-full" />
      <mapContext.Provider value={map}>{children}</mapContext.Provider>
    </div>
  );
}
