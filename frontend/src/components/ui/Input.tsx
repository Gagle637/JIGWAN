import type { ComponentProps } from 'react';

import { cn } from '@/lib/cn';

type InputSize = 'sm' | 'md';

interface InputProps extends Omit<ComponentProps<'input'>, 'size'> {
  size?: InputSize;
}

const sizeClasses: Record<InputSize, string> = {
  sm: 'py-1 text-sm',
  md: 'py-2 text-base',
};

export function Input({ size = 'md', className, ...props }: InputProps) {
  return (
    <input
      className={cn(
        'border-x-0 border-t-0 border-b border-border-strong bg-transparent text-foreground placeholder:text-foreground-muted focus:border-b-2 focus:border-primary focus:outline-none aria-[invalid=true]:border-b-2 aria-[invalid=true]:border-danger disabled:border-dashed disabled:text-foreground-disabled',
        sizeClasses[size],
        className,
      )}
      {...props}
    />
  );
}
