import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { clearSession } from '@/api/session';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';

import { useDeleteAccountMutation, useLogout } from '../queries';
import { useAuthEmail } from '../useAuthSession';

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
        {confirmingDelete
          ? (
              <div className="space-y-2">
                <p className="text-sm text-danger">
                  탈퇴하면 리포트·표시·폴더가 함께 삭제되며 되돌릴 수 없어요.
                </p>
                <div className="flex gap-2">
                  <Button
                    variant="primary"
                    className="bg-danger hover:bg-danger/90"
                    onClick={handleDelete}
                    disabled={deleteAccountMutation.isPending}
                  >
                    정말 탈퇴할게요
                  </Button>
                  <Button variant="ghost" onClick={() => setConfirmingDelete(false)}>
                    취소
                  </Button>
                </div>
              </div>
            )
          : (
              <Button variant="ghost" className="text-danger" onClick={() => setConfirmingDelete(true)}>
                회원 탈퇴
              </Button>
            )}
      </div>
    </Card>
  );
}
