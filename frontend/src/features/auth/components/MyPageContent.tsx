import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { clearSession } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { InfoSection } from '@/components/ui/InfoSection';
import { Confirm } from '@/components/ui/popup/Confirm';

import { useDeleteAccountMutation, useLogout } from '../queries';
import { useAuthEmail } from '../useAuthSession';

function deleteAccountErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return '탈퇴하지 못했어요. 잠시 후 다시 시도해 주세요.';
}

export function MyPageContent() {
  const navigate = useNavigate();
  const email = useAuthEmail();
  const logout = useLogout();
  const deleteAccountMutation = useDeleteAccountMutation();
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  async function handleLogout() {
    // flushSync: true가 없으면 navigate()가 라우터 내부 상태만 "/"로 바꿔둔 채
    // 끝나고, 화면에 커밋되는 건 비동기라 아직 /me인 채로 남아 있다. 그 틈에
    // clearSession으로 isAuthenticated가 false가 되면 ProtectedRoute가 그 "/me"
    // 기준으로 먼저 "/login"으로 리다이렉트해버리고, 그 기록이 뒤로 가기에 남는다.
    await navigate('/', { replace: true, flushSync: true });
    logout();
  }

  function handleDelete() {
    deleteAccountMutation.mutate(undefined, {
      onSuccess: async () => {
        await navigate('/', { replace: true, flushSync: true });
        clearSession();
      },
    });
  }

  return (
    <div className="mx-auto mt-10 w-full max-w-sm border border-border bg-surface px-10 pt-10 pb-8">
      <h2 className="font-serif text-title-lg text-foreground">마이페이지</h2>

      <InfoSection>
        <p className="text-label text-foreground-muted">이메일</p>
        <p className="mb-4 text-body-sm text-foreground">{email ?? '-'}</p>
        <div className="flex items-center justify-between">
          <Button variant="ghost" onClick={handleLogout}>
            로그아웃
          </Button>
          <Button variant="ghost" className="text-danger" onClick={() => setConfirmingDelete(true)}>
            회원 탈퇴
          </Button>
        </div>
        <Confirm
          open={confirmingDelete}
          onConfirm={handleDelete}
          onCancel={() => setConfirmingDelete(false)}
          title="회원 탈퇴"
          description="탈퇴하면 리포트·표시·폴더가 함께 삭제되며 되돌릴 수 없어요."
          confirmLabel="정말 탈퇴할게요"
          variant="danger"
          pending={deleteAccountMutation.isPending}
          error={deleteAccountMutation.isError ? deleteAccountErrorMessage(deleteAccountMutation.error) : null}
        />
      </InfoSection>
    </div>
  );
}
