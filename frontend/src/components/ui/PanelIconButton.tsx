import type { ComponentProps, Ref } from 'react';

import { cn } from '@/lib/cn';

interface PanelIconButtonProps extends ComponentProps<'button'> {
  ref?: Ref<HTMLButtonElement>;
}

export function PanelIconButton({ type = 'button', className, ref, ...props }: PanelIconButtonProps) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        'grid h-7 w-7 flex-none place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground disabled:text-foreground-disabled disabled:hover:bg-transparent disabled:hover:text-foreground-disabled',
        className,
      )}
      {...props}
    />
  );
}
