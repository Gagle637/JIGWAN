import type { CSSProperties } from 'react';
import { Fragment, useId } from 'react';

import { cn } from '@/lib/cn';

interface InkLoaderProps {
  className?: string;
}

interface CoreFilterSpec {
  macroFrequency: number;
  macroScale: number;
  microFrequency: number;
  microScale: number;
  seed: number;
  grainSeed: number;
}

const canvasWidth = 360;
const canvasHeight = 110;
const dotCy = 55;
const dotCenters = [65, 180, 295];
const dotDelays = ['0s', '.42s', '.84s'];

const auraRadius = 42;
const auraViewRadius = 44;
const bleedRadius = 29;
const bleedViewRadius = 66;
const coreRadius = 25;
const coreViewRadius = 52;

const filterRegion = { x: '-25%', y: '-25%', width: '150%', height: '150%' };
const noiseOctaves = 2;

const coreFilterSpecs: CoreFilterSpec[] = [
  { macroFrequency: 0.045, macroScale: 7, microFrequency: 0.22, microScale: 6.5, seed: 11, grainSeed: 5 },
  { macroFrequency: 0.048, macroScale: 7.5, microFrequency: 0.24, microScale: 6.5, seed: 24, grainSeed: 17 },
  { macroFrequency: 0.042, macroScale: 7, microFrequency: 0.21, microScale: 6.8, seed: 39, grainSeed: 29 },
];

const grainMatrix = '0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 -0.16 1';

function layerViewBox(viewRadius: number): string {
  return `${-viewRadius} ${-viewRadius} ${viewRadius * 2} ${viewRadius * 2}`;
}

function layerStyle(cx: number, viewRadius: number, delay: string): CSSProperties {
  const widthPercent = ((viewRadius * 2) / canvasWidth) * 100;
  const heightPercent = ((viewRadius * 2) / canvasHeight) * 100;
  return {
    position: 'absolute',
    left: `${(cx / canvasWidth) * 100 - widthPercent / 2}%`,
    top: `${(dotCy / canvasHeight) * 100 - heightPercent / 2}%`,
    width: `${widthPercent}%`,
    height: `${heightPercent}%`,
    animationDelay: delay,
  };
}

export function InkLoader({ className }: InkLoaderProps) {
  const uid = useId().replace(/:/g, '');
  const auraGradId = `${uid}-paperAuraGrad`;
  const bleedGradId = `${uid}-inkBleedGrad`;
  const coreGradId = `${uid}-inkDeepGrad`;
  const bleedFilterId = `${uid}-hanjiBleed`;
  const coreFilterIds = coreFilterSpecs.map((_, index) => `${uid}-hanjiCore-${index + 1}`);

  return (
    <div role="status" className={cn('relative w-full max-w-[300px]', className)} style={{ aspectRatio: '360 / 110' }}>
      <span className="sr-only">불러오는 중이에요</span>

      <svg aria-hidden="true" width="0" height="0" style={{ position: 'absolute', overflow: 'hidden' }}>
        <defs>
          {coreFilterSpecs.map((spec, index) => (
            <filter key={coreFilterIds[index]} id={coreFilterIds[index]} {...filterRegion}>
              <feTurbulence
                type="fractalNoise"
                baseFrequency={spec.macroFrequency}
                numOctaves={noiseOctaves}
                seed={spec.seed}
                result="macroNoise"
              />
              <feDisplacementMap
                in="SourceGraphic"
                in2="macroNoise"
                scale={spec.macroScale}
                xChannelSelector="R"
                yChannelSelector="G"
                result="macroShape"
              />
              <feTurbulence
                type="fractalNoise"
                baseFrequency={spec.microFrequency}
                numOctaves={noiseOctaves}
                seed={spec.seed}
                result="microFiber"
              />
              <feDisplacementMap
                in="macroShape"
                in2="microFiber"
                scale={spec.microScale}
                xChannelSelector="R"
                yChannelSelector="G"
                result="featheredEdge"
              />
              <feTurbulence
                type="fractalNoise"
                baseFrequency={0.45}
                numOctaves={noiseOctaves}
                seed={spec.grainSeed}
                result="paperGrain"
              />
              <feColorMatrix in="paperGrain" type="matrix" values={grainMatrix} result="grainMask" />
              <feComposite in="featheredEdge" in2="grainMask" operator="in" />
            </filter>
          ))}

          <filter id={bleedFilterId} {...filterRegion}>
            <feTurbulence type="fractalNoise" baseFrequency={0.19} numOctaves={noiseOctaves} seed={14} result="fiberNoise" />
            <feDisplacementMap
              in="SourceGraphic"
              in2="fiberNoise"
              scale={11}
              xChannelSelector="R"
              yChannelSelector="G"
              result="displaced"
            />
            <feGaussianBlur in="displaced" stdDeviation={1.05} />
          </filter>

          <radialGradient id={auraGradId} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#f7f4ec" stopOpacity={0.9} />
            <stop offset="60%" stopColor="#f7f4ec" stopOpacity={0.45} />
            <stop offset="100%" stopColor="#f7f4ec" stopOpacity={0} />
          </radialGradient>
          <radialGradient id={bleedGradId} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#1c1c1a" stopOpacity={0.95} />
            <stop offset="68%" stopColor="#262623" stopOpacity={0.82} />
            <stop offset="90%" stopColor="#33332f" stopOpacity={0.48} />
            <stop offset="100%" stopColor="#33332f" stopOpacity={0} />
          </radialGradient>
          <radialGradient id={coreGradId} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#141412" stopOpacity={1} />
            <stop offset="78%" stopColor="#1b1b19" stopOpacity={0.98} />
            <stop offset="94%" stopColor="#282825" stopOpacity={0.8} />
            <stop offset="100%" stopColor="#282825" stopOpacity={0} />
          </radialGradient>
        </defs>
      </svg>

      {dotCenters.map((cx, index) => (
        <Fragment key={cx}>
          <div className="jg-ink-aura-wrap" style={layerStyle(cx, auraViewRadius, dotDelays[index])}>
            <svg aria-hidden="true" className="h-full w-full" viewBox={layerViewBox(auraViewRadius)} style={{ overflow: 'visible' }}>
              <circle cx={0} cy={0} r={auraRadius} fill={`url(#${auraGradId})`} />
            </svg>
          </div>
          <div className="jg-ink-bleed-wrap" style={layerStyle(cx, bleedViewRadius, dotDelays[index])}>
            <svg aria-hidden="true" className="h-full w-full" viewBox={layerViewBox(bleedViewRadius)} style={{ overflow: 'visible' }}>
              <circle cx={0} cy={0} r={bleedRadius} fill={`url(#${bleedGradId})`} filter={`url(#${bleedFilterId})`} />
            </svg>
          </div>
          <div className="jg-ink-core-wrap" style={layerStyle(cx, coreViewRadius, dotDelays[index])}>
            <svg aria-hidden="true" className="h-full w-full" viewBox={layerViewBox(coreViewRadius)} style={{ overflow: 'visible' }}>
              <circle cx={0} cy={0} r={coreRadius} fill={`url(#${coreGradId})`} filter={`url(#${coreFilterIds[index]})`} />
            </svg>
          </div>
        </Fragment>
      ))}
    </div>
  );
}
