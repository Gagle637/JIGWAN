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

export function withRedirect(path: string, redirectParam: string | null): string {
  if (!redirectParam) return path;
  const redirect = sanitizeRedirectTarget(redirectParam);
  if (redirect === '/') return path;
  return `${path}?redirect=${encodeURIComponent(redirect)}`;
}

export function mapReturnPath(redirectParam: string | null): string {
  const target = sanitizeRedirectTarget(redirectParam);
  const pathname = target.split('?')[0];
  return pathname === '/' ? target : '/';
}
