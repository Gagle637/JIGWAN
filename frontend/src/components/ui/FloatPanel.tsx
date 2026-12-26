import type { ComponentProps, Ref } from 'react';

import { cn } from '@/lib/cn';

interface FloatPanelProps extends ComponentProps<'div'> {
  ref?: Ref<HTMLDivElement>;
}

export function FloatPanel({ className, ref, ...props }: FloatPanelProps) {
  return <div ref={ref} className={cn('w-float-panel border border-border-strong bg-surface p-3', className)} {...props} />;
}
