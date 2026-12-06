import { useState } from 'react';
import { flushSync } from 'react-dom';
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

  function handleLogout() {
    // clearSession을 flushSync로 감싸 ProtectedRoute가 /me에 머무른 채로 먼저
    // 리렌더되고 "/login"으로 리다이렉트하는 것까지 동기적으로 끝내버린다. 그 다음에
    // 우리가 "/"로 navigate하면 그게 마지막 history 변경이 되어 최종적으로 이긴다.
    flushSync(() => {
      logout();
    });
    navigate('/', { replace: true });
  }

  function handleDelete() {
    deleteAccountMutation.mutate(undefined, {
      onSuccess: () => {
        flushSync(() => {
          clearSession();
        });
        navigate('/', { replace: true });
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
