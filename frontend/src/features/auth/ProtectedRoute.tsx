import { Navigate, Outlet, useLocation } from 'react-router-dom';

import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';
import { buildLoginPath } from '@/lib/loginRedirect';

export function ProtectedRoute() {
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const location = useLocation();

  if (isRestoring) return null;

  if (!isAuthenticated) {
    return <Navigate to={buildLoginPath(location)} replace />;
  }

  return <Outlet />;
}
