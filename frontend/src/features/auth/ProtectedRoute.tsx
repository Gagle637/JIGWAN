import { Navigate, Outlet, useLocation } from 'react-router-dom';

import { sanitizeRedirectTarget } from './redirectTarget';
import { useIsAuthenticated, useIsRestoringSession } from './useAuthSession';

export function ProtectedRoute() {
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const location = useLocation();

  if (isRestoring) return null;

  if (!isAuthenticated) {
    const redirect = sanitizeRedirectTarget(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?redirect=${encodeURIComponent(redirect)}`} replace />;
  }

  return <Outlet />;
}
