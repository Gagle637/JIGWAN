import type { FormEvent } from 'react';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';

import { useRequestPasswordResetMutation } from '../queries';
import { validateForgotPasswordFields } from '../validatePasswordReset';
import { AuthScreenLayout } from './AuthScreenLayout';

const requestSentMessage = '가입된 주소라면 재설정 링크를 보냈어요. 1시간 안에 열어 주세요.';

export function ForgotPasswordForm() {
  const requestMutation = useRequestPasswordResetMutation();
  const [email, setEmail] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSent, setIsSent] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const clientErrors = validateForgotPasswordFields(email);
    if (Object.keys(clientErrors).length > 0) {
      setFieldErrors(clientErrors);
      return;
    }

    setFieldErrors({});
    requestMutation.mutate(
      { email },
      {
        onSuccess: () => setIsSent(true),
        onError: (error) => {
          if (error instanceof ApiError && error.fields) {
            setFieldErrors(error.fields);
          } else {
            setFormError(error instanceof Error ? error.message : '요청하지 못했어요. 잠시 후 다시 시도해주세요.');
          }
        },
      },
    );
  }

  return (
    <AuthScreenLayout>
      <div className="w-full max-w-[400px] border border-border bg-surface/92 px-10 pt-10 pb-8">
        <h2 className="font-serif text-[28px] leading-[38px] text-foreground">비밀번호 찾기</h2>
        {isSent
          ? (
              <p className="mt-6 text-sm text-foreground-muted">{requestSentMessage}</p>
            )
          : (
              <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
                {formError && <p className="text-sm text-danger">{formError}</p>}
                <div>
                  <label className="mb-1 block text-[13px] font-medium text-foreground-muted" htmlFor="forgot-email">
                    이메일
                  </label>
                  <Input
                    id="forgot-email"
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
                <Button type="submit" className="h-[52px] w-full" disabled={requestMutation.isPending}>
                  재설정 링크 보내기
                </Button>
              </form>
            )}
        <p className="mt-4 text-center text-sm text-foreground-muted">
          <Link to="/login" className="text-primary hover:underline">로그인으로 돌아가기</Link>
        </p>
      </div>
    </AuthScreenLayout>
  );
}
