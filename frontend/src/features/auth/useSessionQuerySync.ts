import { useEffect, useRef } from 'react';
import { type QueryFilters, useQueryClient } from '@tanstack/react-query';

import { onLoggedOut, useIsAuthenticated, useIsRestoringSession } from '@/api/session';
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
    // removeQueries가 아니라 resetQueries를 쓴다 — 캐시만 지우면 화면에 떠 있는 쿼리는
    // 다시 받아오지 않아서, refresh 실패로 세션이 끊겨도 패널이 로그인 때 받은 응답
    // (my 포함)을 계속 보여준다. resetQueries는 활성 쿼리를 비로그인 상태로 다시 받는다.
    return onLoggedOut(() => {
      queryClient.resetQueries({ predicate: (query) => isUserScopedQuery(query.meta) });
    });
  }, [queryClient]);

  useEffect(() => {
    const previous = previousRef.current;
    const justLoggedIn = !previous.isAuthenticated && isAuthenticated;
    const restoreJustFinished = previous.isRestoring && !isRestoring;

    if (justLoggedIn || restoreJustFinished) {
      const filters: QueryFilters = { predicate: (query) => isUserScopedQuery(query.meta) };
      // refetchQueries가 아니라 invalidateQueries를 쓴다 — 활성 쿼리를 바로 다시 받아오는
      // 것뿐 아니라, 지금 화면에 없는 쿼리도 stale로 표시해둬야 다음에 마운트될 때
      // staleTime이 안 지났다는 이유로 로그인 전 캐시(예: my: null)를 그대로 보여주지 않는다.
      // 먼저 취소하지 않으면 data 없이 진행 중인 비로그인 요청을 invalidateQueries가 그대로 재사용해 my: null이 남는다.
      void queryClient.cancelQueries(filters).then(() => queryClient.invalidateQueries(filters));
    }

    previousRef.current = { isAuthenticated, isRestoring };
  }, [isAuthenticated, isRestoring, queryClient]);
}
