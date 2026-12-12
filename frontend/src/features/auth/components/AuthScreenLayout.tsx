import type { ReactNode } from 'react';

import sealLogin from '@/assets/brand/jigwan-seal-512.webp';
import sansuLandscape from '@/assets/brand/sansu-landscape-2560.webp';

interface AuthScreenLayoutProps {
  children: ReactNode;
}

export function AuthScreenLayout({ children }: AuthScreenLayoutProps) {
  return (
    <div className="relative h-full w-full overflow-hidden bg-background">
      <img
        src={sansuLandscape}
        alt="산수화"
        className="absolute inset-0 h-full w-full object-cover object-left-bottom"
      />
      <div className="relative z-10 flex h-full flex-wrap items-center justify-center gap-10 overflow-y-auto px-8 py-10 md:flex-nowrap md:justify-end md:gap-16 md:pr-18">
        <div className="flex flex-col items-center gap-5">
          <h1
            className="font-brush text-[112px] leading-none tracking-[0.04em] text-foreground"
            style={{ writingMode: 'vertical-rl', textOrientation: 'upright' }}
          >
            지관
          </h1>
          <img src={sealLogin} alt="지관 낙관" className="h-24 w-auto" />
        </div>
        {children}
      </div>
    </div>
  );
}
