import { useEffect, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { isUserScopedQuery } from '@/lib/queryScope';

import { useIsAuthenticated, useIsRestoringSession } from './useAuthSession';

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
      queryClient.removeQueries({ predicate: (query) => isUserScopedQuery(query.meta) });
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
