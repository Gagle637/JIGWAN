import { cn } from '@/lib/cn';

interface ColorSwatchPickerColor {
  value: string;
  name: string;
}

interface ColorSwatchPickerProps {
  colors: readonly ColorSwatchPickerColor[];
  value: string | null;
  onChange: (color: string | null) => void;
  disabled?: boolean;
}

export function ColorSwatchPicker({ colors, value, onChange, disabled }: ColorSwatchPickerProps) {
  const selectedName = colors.find((color) => color.value === value)?.name;

  return (
    <div className="flex flex-wrap items-center gap-2">
      {colors.map((color) => (
        <button
          key={color.value}
          type="button"
          aria-label={color.name}
          aria-pressed={value === color.value}
          title={color.name}
          disabled={disabled}
          onClick={() => onChange(color.value)}
          className={cn(
            'h-6 w-6 rounded-full border-2 p-px',
            value === color.value ? 'border-foreground' : 'border-transparent',
          )}
        >
          <span
            className="block h-full w-full rounded-full border border-border-strong"
            style={{ backgroundColor: color.value }}
          />
        </button>
      ))}
      <button
        type="button"
        aria-pressed={value === null}
        disabled={disabled}
        onClick={() => onChange(null)}
        className={cn(
          'h-6 rounded-full border-2 bg-surface-muted px-2 text-caption text-foreground-muted',
          value === null ? 'border-foreground' : 'border-transparent',
        )}
      >
        없음
      </button>
      {selectedName && <span className="text-caption text-foreground-muted">{selectedName}</span>}
    </div>
  );
}
