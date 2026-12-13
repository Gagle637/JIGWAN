import type { ReactNode } from 'react';
import { faCircleInfo } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

interface DisclaimerProps {
  children: ReactNode;
}

export function Disclaimer({ children }: DisclaimerProps) {
  return (
    <p className="mt-6 flex gap-1.5 text-label text-foreground-muted">
      <FontAwesomeIcon icon={faCircleInfo} className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{children} · 투자 자문이 아닌 참고 정보예요.</span>
    </p>
  );
}
