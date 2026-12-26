import { Navigate, Outlet, useSearchParams } from 'react-router-dom';

import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';
import { sanitizeRedirectTarget } from '@/lib/loginRedirect';

export function GuestOnlyRoute() {
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const [searchParams] = useSearchParams();

  if (isRestoring) return null;

  if (isAuthenticated) {
    return <Navigate to={sanitizeRedirectTarget(searchParams.get('redirect'))} replace />;
  }

  return <Outlet />;
}
