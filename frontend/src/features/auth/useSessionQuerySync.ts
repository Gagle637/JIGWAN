import { useEffect, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';
import { isUserScopedQuery } from '@/lib/queryScope';

interface SessionSnapshot {
  isAuthenticated: boolean;
  isRestoring: boolean;
}

export function useSessionQuerySync(): void {
  const queryClient = useQueryClient();
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const previousRef = useRef<SessionSnapshot>({ isAuthenticated, isRestoring });

  useEffect(() => {
    const previous = previousRef.current;
    const justLoggedOut = previous.isAuthenticated && !isAuthenticated;
    const justLoggedIn = !previous.isAuthenticated && isAuthenticated;
    const restoreJustFinished = previous.isRestoring && !isRestoring;

    if (justLoggedOut) {
      // removeQueries가 아니라 resetQueries를 쓴다 — 캐시만 지우면 화면에 떠 있는 쿼리는
      // 다시 받아오지 않아서, refresh 실패로 세션이 끊겨도 패널이 로그인 때 받은 응답
      // (my 포함)을 계속 보여준다. resetQueries는 활성 쿼리를 비로그인 상태로 다시 받는다.
      queryClient.resetQueries({ predicate: (query) => isUserScopedQuery(query.meta) });
    }
    if (justLoggedIn || restoreJustFinished) {
      // refetchQueries가 아니라 invalidateQueries를 쓴다 — 활성 쿼리를 바로 다시 받아오는
      // 것뿐 아니라, 지금 화면에 없는 쿼리도 stale로 표시해둬야 다음에 마운트될 때
      // staleTime이 안 지났다는 이유로 로그인 전 캐시(예: my: null)를 그대로 보여주지 않는다.
      queryClient.invalidateQueries({ predicate: (query) => isUserScopedQuery(query.meta) });
    }

    previousRef.current = { isAuthenticated, isRestoring };
  }, [isAuthenticated, isRestoring, queryClient]);
}
