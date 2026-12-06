interface LoginPathLocation {
  pathname: string;
  search: string;
}

export function sanitizeRedirectTarget(raw: string | null): string {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) return '/';
  return raw;
}

export function buildLoginPath(location: LoginPathLocation): string {
  if (location.pathname === '/login' || location.pathname === '/signup') return '/login';
  const redirect = sanitizeRedirectTarget(`${location.pathname}${location.search}`);
  return `/login?redirect=${encodeURIComponent(redirect)}`;
}
