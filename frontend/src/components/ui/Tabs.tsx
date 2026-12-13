import type { KeyboardEvent } from 'react';
import { useRef } from 'react';

import { cn } from '@/lib/cn';

interface TabItem<T extends string | number> {
  value: T;
  label: string;
}

interface TabsProps<T extends string | number> {
  'items': TabItem<T>[];
  'value': T;
  'onChange': (value: T) => void;
  'aria-label': string;
}

export function Tabs<T extends string | number>({ items, value, onChange, ...rest }: TabsProps<T>) {
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    event.preventDefault();
    const delta = event.key === 'ArrowRight' ? 1 : -1;
    const nextIndex = (index + delta + items.length) % items.length;
    onChange(items[nextIndex].value);
    tabRefs.current[nextIndex]?.focus();
  }

  return (
    <div className="inline-flex border border-border-strong" role="tablist" aria-label={rest['aria-label']}>
      {items.map((item, index) => (
        <button
          key={item.value}
          ref={(el) => {
            tabRefs.current[index] = el;
          }}
          type="button"
          role="tab"
          aria-selected={item.value === value}
          tabIndex={item.value === value ? 0 : -1}
          onClick={() => onChange(item.value)}
          onKeyDown={(event) => handleKeyDown(event, index)}
          className={cn(
            'h-9 min-w-[72px] px-4 text-button tabular-nums text-foreground-muted hover:text-foreground',
            index > 0 && 'border-l border-border-strong',
            item.value === value && 'bg-foreground text-surface hover:text-surface',
          )}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
