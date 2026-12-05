import type { ComponentProps } from 'react';

import { cn } from '@/lib/cn';

type InputSize = 'sm' | 'md';

interface InputProps extends Omit<ComponentProps<'input'>, 'size'> {
  size?: InputSize;
}

const sizeClasses: Record<InputSize, string> = {
  sm: 'px-2 py-1 text-sm',
  md: 'px-3 py-2 text-sm',
};

export function Input({ size = 'md', className, ...props }: InputProps) {
  return (
    <input
      className={cn(
        'rounded-md border border-border bg-surface text-foreground placeholder:text-foreground-muted focus:outline-none focus:ring-2 focus:ring-primary',
        sizeClasses[size],
        className,
      )}
      {...props}
    />
  );
}
