import type { ComponentProps, Ref } from 'react';

import { cn } from '@/lib/cn';

export type ButtonVariant = 'primary' | 'secondary' | 'text' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md';

interface ButtonProps extends ComponentProps<'button'> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  ref?: Ref<HTMLButtonElement>;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary: 'bg-primary text-primary-foreground hover:bg-primary-hover disabled:bg-surface-muted disabled:text-foreground-disabled',
  secondary: 'border border-border-strong text-foreground hover:border-foreground disabled:border-border disabled:text-foreground-disabled',
  text: 'text-primary hover:underline disabled:text-foreground-disabled',
  ghost: 'text-foreground-muted hover:bg-surface-muted',
  danger: 'bg-danger text-primary-foreground hover:bg-danger/90 disabled:bg-surface-muted disabled:text-foreground-disabled',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'h-9 px-3 text-sm',
  md: 'h-12 px-4 text-[15px]',
};

export function Button({
  variant = 'primary',
  size = 'md',
  type = 'button',
  className,
  ref,
  ...props
}: ButtonProps) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        'rounded-sm font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2',
        variantClasses[variant],
        sizeClasses[size],
        className,
      )}
      {...props}
    />
  );
}
