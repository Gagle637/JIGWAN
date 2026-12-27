import { dongNameSuffix } from '@/features/building/dongName';
import { cn } from '@/lib/cn';

interface BuildingNameLineProps {
  name: string;
  dongName: string | null;
  className?: string;
}

export function BuildingNameLine({ name, dongName, className }: BuildingNameLineProps) {
  const suffix = dongNameSuffix(name, dongName);

  return (
    <span
      className={cn('flex min-w-0 items-baseline gap-x-[0.25em]', className)}
      aria-label={suffix ? `${name} ${suffix}` : name}
    >
      <span aria-hidden="true" className="min-w-0 truncate">
        {name}
      </span>
      {suffix && (
        <span aria-hidden="true" className="max-w-[50%] flex-none truncate">
          {suffix}
        </span>
      )}
    </span>
  );
}
