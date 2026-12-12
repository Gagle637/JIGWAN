import type { FormEvent } from 'react';
import { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { sanitizeRedirectTarget } from '@/lib/loginRedirect';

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
    <AuthScreenLayout>
      <div className="w-full max-w-[400px] border border-border bg-surface/92 px-10 pt-10 pb-8">
        <h2 className="font-serif text-[28px] leading-[38px] text-foreground">로그인</h2>
        <p className="mt-1.5 text-sm text-foreground-muted">대전의 건물을 한 채씩 읽어 드려요.</p>
        <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
          {formError && <p className="text-sm text-danger">{formError}</p>}
          <div>
            <label className="mb-1 block text-[13px] font-medium text-foreground-muted" htmlFor="login-email">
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
            <label className="mb-1 block text-[13px] font-medium text-foreground-muted" htmlFor="login-password">
              비밀번호
            </label>
            <Input
              id="login-password"
              type="password"
              className="h-[52px] w-full"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          <Button type="submit" className="h-[52px] w-full" disabled={loginMutation.isPending}>
            로그인
          </Button>
        </form>
        <div className="mt-4 flex items-center justify-between text-sm text-foreground-muted">
          <Link to="/forgot-password" className="text-primary hover:underline">
            비밀번호를 잊으셨나요?
          </Link>
          <span>
            계정이 없으신가요? <Link to="/signup" className="text-primary hover:underline">회원가입</Link>
          </span>
        </div>
      </div>
    </AuthScreenLayout>
  );
}
