import { Link, Outlet, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { buildLoginPath } from '@/lib/loginRedirect';

export function RootLayout() {
  const location = useLocation();
  const isAuthenticated = useIsAuthenticated();

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center justify-between border-b border-border px-4 py-2">
        <span className="font-semibold text-foreground">지관</span>
        {isAuthenticated
          ? (
              <Link className="text-sm text-foreground-muted hover:text-foreground" to="/me">
                마이페이지
              </Link>
            )
          : (
              <div className="flex items-center gap-3">
                <Link
                  className="text-sm text-foreground-muted hover:text-foreground"
                  to={buildLoginPath(location)}
                >
                  로그인
                </Link>
                <Link className="text-sm text-foreground-muted hover:text-foreground" to="/signup">
                  회원가입
                </Link>
              </div>
            )}
      </header>
      <main className="flex-1 overflow-hidden">
        <Outlet />
      </main>
    </div>
  );
}
