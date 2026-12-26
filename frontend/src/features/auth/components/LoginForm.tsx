import type { FormEvent } from 'react';
import { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { sanitizeRedirectTarget, withRedirect } from '@/lib/loginRedirect';

import { useLoginMutation } from '../queries';
import { AuthScreenLayout } from './AuthScreenLayout';

interface LoginLocationState {
  email?: string;
}

function hasEmailState(state: unknown): state is LoginLocationState {
  return typeof state === 'object' && state !== null;
}

function prefillEmailFrom(state: unknown): string {
  if (hasEmailState(state) && typeof state.email === 'string') {
    return state.email;
  }
  return '';
}

export function LoginForm() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const redirectParam = searchParams.get('redirect');
  const loginMutation = useLoginMutation();
  const [email, setEmail] = useState(() => prefillEmailFrom(location.state));
  const [password, setPassword] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [isInvalidCredentials, setIsInvalidCredentials] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setIsInvalidCredentials(false);

    loginMutation.mutate(
      { email, password },
      {
        onSuccess: () => {
          const redirect = sanitizeRedirectTarget(redirectParam);
          navigate(redirect, { replace: true });
        },
        onError: (error) => {
          if (error instanceof ApiError && error.code === 'UNAUTHORIZED') {
            setIsInvalidCredentials(true);
          } else {
            setFormError(error instanceof Error ? error.message : '로그인에 실패했어요.');
          }
        },
      },
    );
  }

  return (
    <AuthScreenLayout
      title="로그인"
      switchPrompt="계정이 없으신가요?"
      switchLinkLabel="회원가입"
      switchLinkTo={withRedirect('/signup', redirectParam)}
    >
      <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
        {formError && <p className="text-sm text-danger">{formError}</p>}
        <div>
          <label className="mb-1 block text-label text-foreground-muted" htmlFor="login-email">
            이메일
          </label>
          <Input
            id="login-email"
            type="email"
            className="h-[52px] w-full"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        <div>
          <label className="mb-1 block text-label text-foreground-muted" htmlFor="login-password">
            비밀번호
          </label>
          <Input
            id="login-password"
            type="password"
            className="h-[52px] w-full"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={isInvalidCredentials}
            aria-describedby={isInvalidCredentials ? 'login-password-error' : undefined}
          />
          {isInvalidCredentials && (
            <p id="login-password-error" className="mt-1 text-xs text-danger">
              이메일 또는 비밀번호가 맞지 않아요.
            </p>
          )}
        </div>
        <Button type="submit" className="h-[52px] w-full" disabled={loginMutation.isPending}>
          로그인
        </Button>
        <div className="flex justify-end text-sm text-foreground-muted">
          <Link to={withRedirect('/forgot-password', redirectParam)} className="text-primary hover:underline">
            비밀번호를 잊으셨나요?
          </Link>
        </div>
      </form>
    </AuthScreenLayout>
  );
}
