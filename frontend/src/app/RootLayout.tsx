import { Link, Outlet, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import dancheongBandPlain from '@/assets/brand/dancheong-band-plain.webp';
import dancheongBand from '@/assets/brand/dancheong-band.webp';
import sealHeader from '@/assets/brand/jigwan-seal-128.png';
import { LoadingOverlay } from '@/components/ui/LoadingOverlay';
import { Toast } from '@/components/ui/Toast';
import { buildLoginPath } from '@/lib/loginRedirect';
import { useIsMobile } from '@/lib/useIsMobile';

const headerLinkClassName
  = 'text-button text-foreground-muted hover:text-foreground aria-[current=page]:text-foreground aria-[current=page]:underline aria-[current=page]:underline-offset-8 aria-[current=page]:[text-decoration-thickness:2px]';

export function RootLayout() {
  const location = useLocation();
  const isAuthenticated = useIsAuthenticated();
  const isMobile = useIsMobile();
  const hideHeader = isMobile && location.pathname === '/';

  return (
    <div className="flex h-dvh flex-col">
      {!hideHeader && (
        <header className="relative z-40">
          <div className="flex h-[60px] items-center justify-between bg-surface px-5">
            <Link to="/" aria-label="지관 처음 화면" className="flex items-center gap-2">
              <img src={sealHeader} alt="" className="h-9 w-auto" />
              <span className="font-brush text-2xl text-foreground">지관</span>
            </Link>
            {isAuthenticated
              ? (
                  <Link
                    className={headerLinkClassName}
                    to="/me"
                    aria-current={location.pathname === '/me' ? 'page' : undefined}
                  >
                    마이페이지
                  </Link>
                )
              : (
                  <div className="flex items-center gap-6">
                    <Link
                      className={headerLinkClassName}
                      to={buildLoginPath(location)}
                      aria-current={location.pathname === '/login' ? 'page' : undefined}
                    >
                      로그인
                    </Link>
                    <Link
                      className={headerLinkClassName}
                      to="/signup"
                      aria-current={location.pathname === '/signup' ? 'page' : undefined}
                    >
                      회원가입
                    </Link>
                  </div>
                )}
          </div>
          <div
            aria-hidden="true"
            className="relative z-10 flex overflow-hidden pointer-events-none"
            style={{
              height: 'var(--dancheong-header)',
              marginTop: 'calc(var(--dancheong-header-lift) * -1)',
              marginBottom: 'calc(var(--dancheong-header-tuck) * -1)',
            }}
          >
            <span
              className="min-w-0 flex-1"
              style={{ background: `url(${dancheongBandPlain}) right center / auto 100% repeat-x` }}
            />
            <span
              className="flex-none"
              style={{ aspectRatio: '2172 / 67', background: `url(${dancheongBand}) center / 100% 100% no-repeat` }}
            />
            <span
              className="min-w-0 flex-1"
              style={{ background: `url(${dancheongBandPlain}) left center / auto 100% repeat-x` }}
            />
          </div>
        </header>
      )}
      <main className="flex-1 overflow-hidden">
        <Outlet />
      </main>
      <Toast />
      <LoadingOverlay />
    </div>
  );
}
