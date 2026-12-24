import { useEffect, useRef, type ComponentProps } from 'react';

import { cn } from '@/lib/cn';

interface TextareaProps extends ComponentProps<'textarea'> {
  autoResize?: boolean;
}

export function Textarea({ className, autoResize = false, value, ...props }: TextareaProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!autoResize) return;
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight}px`;
  }, [autoResize, value]);

  return (
    <textarea
      ref={textareaRef}
      value={value}
      className={cn(
        'border-x-0 border-t-0 border-b border-border-strong bg-transparent py-2 text-base leading-[26px] text-foreground placeholder:text-foreground-muted focus:border-b-2 focus:border-primary focus:outline-none aria-[invalid=true]:border-b-2 aria-[invalid=true]:border-danger disabled:border-dashed disabled:text-foreground-disabled',
        autoResize ? 'min-h-[68px] max-h-[172px] resize-none overflow-y-auto' : 'min-h-28',
        className,
      )}
      {...props}
    />
  );
}
