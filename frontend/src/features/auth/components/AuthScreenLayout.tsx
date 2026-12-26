import type { ReactNode } from 'react';
import { faChevronLeft } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useSearchParams } from 'react-router-dom';

import sealHeader from '@/assets/brand/jigwan-seal-128.png';
import sealLogin from '@/assets/brand/jigwan-seal-512.webp';
import sansuLandscape from '@/assets/brand/sansu-landscape-2560.webp';
import { mapReturnPath } from '@/lib/loginRedirect';
import { useIsMobile } from '@/lib/useIsMobile';

interface AuthScreenLayoutProps {
  title: string;
  switchPrompt?: string;
  switchLinkLabel: string;
  switchLinkTo: string;
  children: ReactNode;
}

export function AuthScreenLayout({ title, switchPrompt, switchLinkLabel, switchLinkTo, children }: AuthScreenLayoutProps) {
  const isMobile = useIsMobile();
  const [searchParams] = useSearchParams();
  const backTo = mapReturnPath(searchParams.get('redirect'));

  return (
    <div className="relative h-full w-full overflow-hidden bg-background">
      {!isMobile && (
        <img
          src={sansuLandscape}
          alt="산수화"
          className="absolute inset-0 h-full w-full object-cover object-left-bottom"
        />
      )}
      <div className="relative z-10 flex h-full flex-col items-center gap-10 overflow-y-auto px-m-inset pt-6 pb-3 md:flex-row md:flex-nowrap md:justify-end md:px-8 md:py-10 md:pr-18 md:gap-16">
        <div className="hidden flex-col items-center gap-5 md:flex">
          {!isMobile && (
            <>
              <h1
                className="font-brush text-[112px] leading-none tracking-[0.04em] text-foreground"
                style={{ writingMode: 'vertical-rl', textOrientation: 'upright' }}
              >
                지관
              </h1>
              <img src={sealLogin} alt="지관 낙관" className="h-24 w-auto" />
            </>
          )}
        </div>
        <div className="my-auto flex w-full max-w-[400px] flex-col gap-3 md:my-0 md:w-[400px]">
          <div className="w-full border border-border-strong bg-surface px-5 pt-7 pb-6 md:border-border md:bg-surface/92 md:px-10 md:pt-10 md:pb-8">
            {isMobile && (
              <div className="mb-1 flex items-center justify-center gap-2">
                <img src={sealHeader} alt="" className="h-10 w-auto" />
                <span className="font-brush text-[30px] text-foreground">지관</span>
              </div>
            )}
            <h2 className="text-center font-serif text-[22px]/[30px] text-foreground md:text-left md:text-title-lg">
              {title}
            </h2>
            {children}
          </div>
          <div className="w-full border border-border bg-surface px-4 py-3.5 text-center text-body-sm text-foreground-muted md:bg-surface/92">
            {switchPrompt && <span>{switchPrompt} </span>}
            <Link to={switchLinkTo} className="text-primary hover:underline">
              {switchLinkLabel}
            </Link>
          </div>
          {isMobile && (
            <Link
              to={backTo}
              replace
              className="flex min-h-11 items-center justify-center gap-1.5 self-center px-3 text-body-sm text-foreground-muted"
            >
              <FontAwesomeIcon icon={faChevronLeft} className="h-3.5 w-3.5" aria-hidden="true" />
              지도로 돌아가기
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
