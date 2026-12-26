import type { ComponentProps, Ref } from 'react';

import { cn } from '@/lib/cn';

export type PanelIconButtonSize = 'sm' | 'md';

interface PanelIconButtonProps extends ComponentProps<'button'> {
  size?: PanelIconButtonSize;
  ref?: Ref<HTMLButtonElement>;
}

const sizeClasses: Record<PanelIconButtonSize, string> = {
  sm: 'h-7 w-7',
  md: 'h-9 w-9',
};

export function PanelIconButton({ size = 'md', type = 'button', className, ref, ...props }: PanelIconButtonProps) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        'grid flex-none place-content-center rounded-sm text-foreground-muted hover:bg-surface-muted hover:text-foreground disabled:text-foreground-disabled disabled:hover:bg-transparent disabled:hover:text-foreground-disabled',
        sizeClasses[size],
        className,
      )}
      {...props}
    />
  );
}
