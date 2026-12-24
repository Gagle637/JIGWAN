import type { ReactNode } from 'react';
import { faCircleInfo } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

interface DisclaimerProps {
  children: ReactNode;
  variant?: 'advice' | 'source';
}

export function Disclaimer({ children, variant = 'advice' }: DisclaimerProps) {
  if (variant === 'source') {
    return (
      <div className="mt-4 bg-surface-muted p-4 text-label text-foreground-muted">
        <span className="mb-0.5 block text-caption font-semibold text-foreground">제공처 고지 · 생활안전지도</span>
        {children}
      </div>
    );
  }
  return (
    <p className="mt-6 flex gap-1.5 text-label text-foreground-muted">
      <FontAwesomeIcon icon={faCircleInfo} className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{children} · 투자 자문이 아닌 참고 정보예요.</span>
    </p>
  );
}
