interface EmptyValueProps {
  reason: string;
}

export function EmptyValue({ reason }: EmptyValueProps) {
  return (
    <span className="flex flex-col items-end">
      <span className="text-body text-foreground-muted">데이터 없음</span>
      <span className="text-label text-foreground-muted">{reason}</span>
    </span>
  );
}
