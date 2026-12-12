import type { FormEvent } from 'react';
import { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { sanitizeRedirectTarget } from '@/lib/loginRedirect';

import { useLoginMutation } from '../queries';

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

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.code === 'UNAUTHORIZED') {
    return '이메일 또는 비밀번호가 맞지 않아요.';
  }
  return error instanceof Error ? error.message : '로그인에 실패했어요.';
}

export function LoginForm() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const loginMutation = useLoginMutation();
  const [email, setEmail] = useState(() => prefillEmailFrom(location.state));
  const [password, setPassword] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    loginMutation.mutate(
      { email, password },
      {
        onSuccess: () => {
          const redirect = sanitizeRedirectTarget(searchParams.get('redirect'));
          navigate(redirect, { replace: true });
        },
        onError: (error) => setFormError(loginErrorMessage(error)),
      },
    );
  }

  return (
    <Card title="로그인" className="mx-auto mt-10 w-full max-w-sm">
      <form className="space-y-3" onSubmit={handleSubmit}>
        {formError && <p className="text-sm text-danger">{formError}</p>}
        <div>
          <label className="mb-1 block text-sm text-foreground-muted" htmlFor="login-email">
            이메일
          </label>
          <Input
            id="login-email"
            type="email"
            className="w-full"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        <div>
          <label className="mb-1 block text-sm text-foreground-muted" htmlFor="login-password">
            비밀번호
          </label>
          <Input
            id="login-password"
            type="password"
            className="w-full"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
        <Button type="submit" className="w-full" disabled={loginMutation.isPending}>
          로그인
        </Button>
      </form>
      <p className="mt-3 text-center text-sm text-foreground-muted">
        계정이 없으신가요?{' '}
        <Link to="/signup" className="text-primary underline">
          회원가입
        </Link>
      </p>
    </Card>
  );
}
