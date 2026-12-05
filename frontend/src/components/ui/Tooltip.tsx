import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { createPopper, type Instance } from '@popperjs/core';

interface TooltipProps {
  content: string;
}

export function Tooltip({ content }: TooltipProps) {
  const [isOpen, setIsOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const tooltipRef = useRef<HTMLDivElement>(null);
  const popperRef = useRef<Instance | null>(null);

  useEffect(() => {
    if (!isOpen || !triggerRef.current || !tooltipRef.current) return;

    popperRef.current = createPopper(triggerRef.current, tooltipRef.current, {
      placement: 'top',
      modifiers: [{ name: 'offset', options: { offset: [0, 8] } }],
    });

    return () => {
      popperRef.current?.destroy();
      popperRef.current = null;
    };
  }, [isOpen]);

  return (
    <span className="relative inline-flex">
      <button
        ref={triggerRef}
        type="button"
        aria-label="안내"
        className="flex h-4 w-4 items-center justify-center rounded-full border border-border text-[10px] text-foreground-muted"
        onMouseEnter={() => setIsOpen(true)}
        onMouseLeave={() => setIsOpen(false)}
        onFocus={() => setIsOpen(true)}
        onBlur={() => setIsOpen(false)}
      >
        i
      </button>
      {isOpen
        && createPortal(
          <div
            ref={tooltipRef}
            role="tooltip"
            className="z-30 max-w-64 rounded-md border border-border bg-surface p-2 text-xs text-foreground shadow-sm"
          >
            {content}
          </div>,
          document.body,
        )}
    </span>
  );
}
