import type { ComponentProps, ReactNode } from 'react';
import { faCheck } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { cn } from '@/lib/cn';

interface CheckboxProps extends Omit<ComponentProps<'input'>, 'type'> {
  label: ReactNode;
}

export function Checkbox({ label, className, disabled, ...props }: CheckboxProps) {
  return (
    <label className={cn('flex items-center gap-2.5 text-label text-foreground', disabled && 'text-foreground-muted', className)}>
      <span className="relative inline-flex h-[18px] w-[18px] shrink-0">
        <input type="checkbox" disabled={disabled} className="peer sr-only" {...props} />
        <span
          className={cn(
            'h-[18px] w-[18px] rounded-sm border border-border-strong bg-surface',
            'peer-checked:border-primary peer-checked:bg-primary',
            'peer-disabled:border-border peer-disabled:bg-surface-muted',
            'peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-2',
          )}
        />
        <FontAwesomeIcon
          icon={faCheck}
          className="pointer-events-none absolute inset-0 m-auto hidden h-[10px] w-[10px] text-primary-foreground peer-checked:block"
        />
      </span>
      {label}
    </label>
  );
}
