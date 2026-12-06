import { cn } from '@/lib/cn';

interface ColorSwatchPickerProps {
  colors: readonly string[];
  value: string | null;
  onChange: (color: string | null) => void;
  disabled?: boolean;
}

export function ColorSwatchPicker({ colors, value, onChange, disabled }: ColorSwatchPickerProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {colors.map((color) => (
        <button
          key={color}
          type="button"
          aria-label={`색상 ${color} 선택`}
          disabled={disabled}
          onClick={() => onChange(color)}
          className={cn(
            'h-6 w-6 rounded-full border-2',
            value === color ? 'border-foreground' : 'border-transparent',
          )}
          style={{ backgroundColor: color }}
        />
      ))}
      <button
        type="button"
        disabled={disabled}
        onClick={() => onChange(null)}
        className={cn(
          'h-6 rounded-full border-2 bg-surface-muted px-2 text-[10px] text-foreground-muted',
          value === null ? 'border-foreground' : 'border-transparent',
        )}
      >
        없음
      </button>
    </div>
  );
}
