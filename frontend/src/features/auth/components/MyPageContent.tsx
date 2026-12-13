import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { ApiError } from '@/api/fetch';
import { clearSession } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Confirm } from '@/components/ui/popup/Confirm';

import { useDeleteAccountMutation, useLogout } from '../queries';
import { useAuthEmail } from '../useAuthSession';

function deleteAccountErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return '탈퇴하지 못했어요. 잠시 후 다시 시도해주세요.';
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
    <Card title="마이페이지" className="mx-auto mt-10 w-full max-w-sm">
      <p className="text-sm text-foreground-muted">이메일</p>
      <p className="mb-4 text-sm text-foreground">{email ?? '-'}</p>
      <Button variant="ghost" onClick={handleLogout}>
        로그아웃
      </Button>

      <div className="mt-6 border-t border-border pt-4">
        <Button variant="ghost" className="text-danger" onClick={() => setConfirmingDelete(true)}>
          회원 탈퇴
        </Button>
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
      </div>
    </Card>
  );
}
