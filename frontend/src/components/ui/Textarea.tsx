import type { ComponentProps } from 'react';

import { cn } from '@/lib/cn';

export function Textarea({ className, ...props }: ComponentProps<'textarea'>) {
  return (
    <textarea
      className={cn(
        'min-h-28 border-x-0 border-t-0 border-b border-border-strong bg-transparent py-2 text-base leading-[26px] text-foreground placeholder:text-foreground-muted focus:border-b-2 focus:border-primary focus:outline-none aria-[invalid=true]:border-b-2 aria-[invalid=true]:border-danger disabled:border-dashed disabled:text-foreground-disabled',
        className,
      )}
      {...props}
    />
  );
}
