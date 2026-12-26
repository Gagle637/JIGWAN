import type { FormEvent } from 'react';
import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { withRedirect } from '@/lib/loginRedirect';

import { useRegisterMutation } from '../queries';
import { validateSignupFields } from '../validateSignup';
import { AuthScreenLayout } from './AuthScreenLayout';

export function SignupForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const redirectParam = searchParams.get('redirect');
  const registerMutation = useRegisterMutation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [privacyConsent, setPrivacyConsent] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
  const [formError, setFormError] = useState<string | null>(null);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const clientErrors = validateSignupFields(email, password, privacyConsent);
    if (Object.keys(clientErrors).length > 0) {
      setFieldErrors(clientErrors);
      return;
    }

    setFieldErrors({});
    registerMutation.mutate(
      { email, password, privacy_consent: privacyConsent },
      {
        onSuccess: () => navigate(withRedirect('/login', redirectParam), { replace: true, state: { email } }),
        onError: (error) => {
          if (error instanceof ApiError && error.fields) {
            setFieldErrors(error.fields);
          } else {
            setFormError(error instanceof Error ? error.message : '회원가입에 실패했어요.');
          }
        },
      },
    );
  }

  return (
    <AuthScreenLayout
      title="회원가입"
      switchPrompt="이미 계정이 있으신가요?"
      switchLinkLabel="로그인"
      switchLinkTo={withRedirect('/login', redirectParam)}
    >
      <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
        {formError && <p className="text-sm text-danger">{formError}</p>}
        <div>
          <label className="mb-1 block text-label text-foreground-muted" htmlFor="signup-email">
            이메일
          </label>
          <Input
            id="signup-email"
            type="email"
            className="h-[52px] w-full"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          {fieldErrors.email?.map((message) => (
            <p key={message} className="mt-1 text-xs text-danger">
              {message}
            </p>
          ))}
        </div>
        <div>
          <label className="mb-1 block text-label text-foreground-muted" htmlFor="signup-password">
            비밀번호
          </label>
          <Input
            id="signup-password"
            type="password"
            className="h-[52px] w-full"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          {fieldErrors.password?.map((message) => (
            <p key={message} className="mt-1 text-xs text-danger">
              {message}
            </p>
          ))}
        </div>
        <div>
          <label className="flex items-center gap-2 text-sm text-foreground-muted">
            <input
              type="checkbox"
              checked={privacyConsent}
              onChange={(event) => setPrivacyConsent(event.target.checked)}
            />
            개인정보 수집에 동의합니다.
          </label>
          {fieldErrors.privacy_consent?.map((message) => (
            <p key={message} className="mt-1 text-xs text-danger">
              {message}
            </p>
          ))}
        </div>
        <Button type="submit" className="h-[52px] w-full" disabled={registerMutation.isPending}>
          회원가입
        </Button>
      </form>
    </AuthScreenLayout>
  );
}
