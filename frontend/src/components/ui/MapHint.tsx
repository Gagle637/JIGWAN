interface MapHintProps {
  message: string;
}

export function MapHint({ message }: MapHintProps) {
  return (
    <div className="pointer-events-none absolute top-4 left-1/2 z-10 -translate-x-1/2 border border-border-strong bg-surface px-3 py-1.5 text-body-sm text-foreground">
      {message}
    </div>
  );
}
