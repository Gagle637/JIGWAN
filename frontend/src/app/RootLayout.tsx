import { faChevronLeft } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import dancheongBandPlain from '@/assets/brand/dancheong-band-plain.webp';
import dancheongBand from '@/assets/brand/dancheong-band.webp';
import sealHeader from '@/assets/brand/jigwan-seal-128.png';
import { LoadingOverlay } from '@/components/ui/LoadingOverlay';
import { Toast } from '@/components/ui/Toast';
import { buildLoginPath } from '@/lib/loginRedirect';
import { readMePageReturnState } from '@/lib/mePageReturnState';
import { useIsMobile } from '@/lib/useIsMobile';

const headerLinkClassName
  = 'text-button text-foreground-muted hover:text-foreground aria-[current=page]:text-foreground aria-[current=page]:underline aria-[current=page]:underline-offset-8 aria-[current=page]:[text-decoration-thickness:2px]';

const mobileHiddenHeaderPaths = ['/', '/login', '/signup', '/forgot-password', '/reset-password'];

export function RootLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const isAuthenticated = useIsAuthenticated();
  const isMobile = useIsMobile();
  const hideHeader = isMobile && mobileHiddenHeaderPaths.includes(location.pathname);
  const isMobileMePage = isMobile && location.pathname === '/me';

  function handleMePageBack() {
    const from = readMePageReturnState(location.state);
    if (from) navigate(-1);
    else navigate('/', { replace: true });
  }

  return (
    <div className="flex h-dvh flex-col">
      {!hideHeader && (
        <header className="relative z-40">
          {isMobileMePage
            ? (
                <div className="px-m-inset pt-m-inset">
                  <button
                    type="button"
                    onClick={handleMePageBack}
                    className="flex h-control-height w-full items-center gap-2 border border-border-strong bg-surface px-3.5 text-button text-foreground"
                  >
                    <FontAwesomeIcon icon={faChevronLeft} className="h-3.5 w-3.5" aria-hidden="true" />
                    마이페이지
                  </button>
                </div>
              )
            : (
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
                          state={{ from: location.pathname + location.search }}
                          aria-current={location.pathname === '/me' ? 'page' : undefined}
                        >
                          마이페이지
                        </Link>
                      )
                    : (
                        <Link
                          className={headerLinkClassName}
                          to={buildLoginPath(location)}
                          aria-current={location.pathname === '/login' ? 'page' : undefined}
                        >
                          로그인
                        </Link>
                      )}
                </div>
              )}
          {!isMobileMePage && (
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
          )}
        </header>
      )}
      <main className="min-h-0 flex-1 overflow-clip">
        <Outlet />
      </main>
      <Toast />
      <LoadingOverlay />
    </div>
  );
}
