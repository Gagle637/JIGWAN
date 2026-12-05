interface MapHintProps {
  message: string;
}

export function MapHint({ message }: MapHintProps) {
  return (
    <div className="pointer-events-none absolute top-4 left-1/2 z-10 -translate-x-1/2 rounded-md bg-primary/80 px-3 py-1.5 text-sm text-primary-foreground">
      {message}
    </div>
  );
}
