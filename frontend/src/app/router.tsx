import { createBrowserRouter, Navigate } from 'react-router-dom';

import { GuestOnlyRoute } from '@/features/auth/GuestOnlyRoute';
import { ProtectedRoute } from '@/features/auth/ProtectedRoute';
import { LoginPage } from '@/pages/LoginPage';
import { MapPage } from '@/pages/MapPage';
import { MePage } from '@/pages/MePage';
import { SignupPage } from '@/pages/SignupPage';

import { RootLayout } from './RootLayout';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <RootLayout />,
    children: [
      { index: true, element: <MapPage /> },
      {
        element: <GuestOnlyRoute />,
        children: [
          { path: 'login', element: <LoginPage /> },
          { path: 'signup', element: <SignupPage /> },
        ],
      },
      {
        element: <ProtectedRoute />,
        children: [{ path: 'me', element: <MePage /> }],
      },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]);
