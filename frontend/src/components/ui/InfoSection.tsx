import type { ReactNode } from 'react';

interface InfoSectionProps {
  title?: string;
  meta?: ReactNode;
  children: ReactNode;
}

export function InfoSection({ title, meta, children }: InfoSectionProps) {
  return (
    <section className="border-b border-border py-8">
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
