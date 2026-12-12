import type { FormEvent } from 'react';
import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useToastStore } from '@/stores/toastStore';

import { useConfirmPasswordResetMutation } from '../queries';
import { validateResetPasswordFields } from '../validatePasswordReset';
import { AuthScreenLayout } from './AuthScreenLayout';

export function ResetPasswordForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const uid = searchParams.get('uid') ?? '';
  const token = searchParams.get('token') ?? '';
  const confirmMutation = useConfirmPasswordResetMutation();
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
  const [isTokenInvalid, setIsTokenInvalid] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const clientErrors = validateResetPasswordFields(newPassword, confirmPassword);
    if (Object.keys(clientErrors).length > 0) {
      setFieldErrors(clientErrors);
      return;
    }

    setFieldErrors({});
    setIsTokenInvalid(false);
    confirmMutation.mutate(
      { uid, token, new_password: newPassword },
      {
        onSuccess: () => {
          useToastStore.getState().push({
            key: 'password-reset-success',
            tone: 'success',
            message: '비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.',
          });
          navigate('/login', { replace: true });
        },
        onError: (error) => {
          if (error instanceof ApiError && error.fields?.token) {
            setIsTokenInvalid(true);
          } else if (error instanceof ApiError && error.fields) {
            setFieldErrors(error.fields);
          }
        },
      },
    );
  }

  return (
    <AuthScreenLayout>
      <div className="w-full max-w-[400px] border border-border bg-surface/92 px-10 pt-10 pb-8">
        <h2 className="font-serif text-[28px] leading-[38px] text-foreground">비밀번호 재설정</h2>
        {isTokenInvalid
          ? (
              <div className="mt-6 space-y-3">
                <p className="text-sm text-danger">
                  링크가 만료되었거나 이미 사용했어요. 다시 요청해 주세요.
                </p>
                <Link to="/forgot-password" className="text-sm text-primary hover:underline">
                  재설정 다시 요청하기
                </Link>
              </div>
            )
          : (
              <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
                <div>
                  <label className="mb-1 block text-[13px] font-medium text-foreground-muted" htmlFor="reset-new-password">
                    새 비밀번호
                  </label>
                  <Input
                    id="reset-new-password"
                    type="password"
                    className="h-[52px] w-full"
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                  />
                  {fieldErrors.new_password?.map((message) => (
                    <p key={message} className="mt-1 text-xs text-danger">
                      {message}
                    </p>
                  ))}
                </div>
                <div>
                  <label className="mb-1 block text-[13px] font-medium text-foreground-muted" htmlFor="reset-confirm-password">
                    새 비밀번호 확인
                  </label>
                  <Input
                    id="reset-confirm-password"
                    type="password"
                    className="h-[52px] w-full"
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                  />
                  {fieldErrors.confirm_password?.map((message) => (
                    <p key={message} className="mt-1 text-xs text-danger">
                      {message}
                    </p>
                  ))}
                </div>
                <Button type="submit" className="h-[52px] w-full" disabled={confirmMutation.isPending}>
                  비밀번호 바꾸기
                </Button>
              </form>
            )}
      </div>
    </AuthScreenLayout>
  );
}
