import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { IconDefinition } from '@fortawesome/fontawesome-svg-core';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { cn } from '@/lib/cn';

export interface MenuItemConfig {
  key: string;
  label: string;
  icon?: IconDefinition;
  onSelect: () => void;
  variant?: 'danger';
}

interface MenuProps {
  open: boolean;
  anchor: { x: number; y: number } | null;
  items: MenuItemConfig[];
  onClose: () => void;
  placement?: 'bottom' | 'top';
  itemMinHeightPx?: number;
}

const viewportMargin = 8;

export function Menu({ open, anchor, items, onClose, placement = 'bottom', itemMinHeightPx }: MenuProps) {
  const menuRef = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState<{ left: number; top: number } | null>(null);

  useLayoutEffect(() => {
    if (!open || !anchor) {
      setPosition(null);
      return;
    }
    const el = menuRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const left = Math.min(anchor.x, window.innerWidth - rect.width - viewportMargin);
    const top = placement === 'top'
      ? Math.max(viewportMargin, anchor.y - rect.height)
      : Math.min(anchor.y, window.innerHeight - rect.height - viewportMargin);
    setPosition({ left: Math.max(viewportMargin, left), top: Math.max(viewportMargin, top) });
  }, [open, anchor, placement]);

  useEffect(() => {
    if (!open) return;
    menuRef.current?.querySelector<HTMLButtonElement>('[role="menuitem"]')?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;

    function handlePointerDown(event: MouseEvent) {
      if (event.target instanceof Node && menuRef.current?.contains(event.target)) return;
      onClose();
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose();
        return;
      }
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
      const menuItems = Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') ?? []);
      if (menuItems.length === 0) return;
      event.preventDefault();
      const currentIndex = menuItems.findIndex((item) => item === document.activeElement);
      const delta = event.key === 'ArrowDown' ? 1 : -1;
      const nextIndex = (currentIndex + delta + menuItems.length) % menuItems.length;
      menuItems[nextIndex].focus();
    }

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, onClose]);

  if (!open || !anchor) return null;

  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      style={{ left: position?.left ?? anchor.x, top: position?.top ?? anchor.y, visibility: position ? 'visible' : 'hidden' }}
      className="pointer-events-auto fixed z-50 min-w-40 border border-border-strong bg-surface py-1 shadow-sm"
    >
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          role="menuitem"
          className={cn(
            'flex w-full items-center gap-2 whitespace-nowrap px-3 py-1.5 text-left text-label focus:outline-none',
            item.variant === 'danger' ? 'text-danger hover:bg-danger-soft focus:bg-danger-soft' : 'text-foreground hover:bg-surface-muted focus:bg-surface-muted',
          )}
          style={itemMinHeightPx ? { minHeight: itemMinHeightPx } : undefined}
          onClick={() => {
            onClose();
            item.onSelect();
          }}
        >
          <span className="flex h-3 w-3 flex-shrink-0 items-center justify-center">
            {item.icon && <FontAwesomeIcon icon={item.icon} className="h-3 w-3" />}
          </span>
          {item.label}
        </button>
      ))}
    </div>,
    document.body,
  );
}
