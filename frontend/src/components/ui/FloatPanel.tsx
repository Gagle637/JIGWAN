import type { ComponentProps } from 'react';

import { cn } from '@/lib/cn';

type FloatPanelProps = ComponentProps<'div'>;

export function FloatPanel({ className, ...props }: FloatPanelProps) {
  return <div className={cn('w-float-panel border border-border-strong bg-surface p-3', className)} {...props} />;
}
