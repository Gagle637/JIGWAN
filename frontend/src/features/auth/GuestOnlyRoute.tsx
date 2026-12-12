import { Navigate, Outlet } from 'react-router-dom';

import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';

export function GuestOnlyRoute() {
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();

  if (isRestoring) return null;

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
