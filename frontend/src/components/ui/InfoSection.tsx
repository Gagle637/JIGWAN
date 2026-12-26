import type { ReactNode } from 'react';

import { cn } from '@/lib/cn';

interface InfoSectionProps {
  title?: string;
  meta?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function InfoSection({ title, meta, className, children }: InfoSectionProps) {
  return (
    <section className={cn('border-b border-border py-8', className)}>
      {(title || meta) && (
        <div className="mb-4 flex items-baseline justify-between gap-3">
          {title && <h3 className="font-serif text-title-md text-foreground">{title}</h3>}
          {meta && <span className="text-label text-foreground-muted">{meta}</span>}
        </div>
      )}
      {children}
    </section>
  );
}
