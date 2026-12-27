import { useLayoutEffect, useRef, useState } from 'react';
import { faChevronLeft } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { cn } from '@/lib/cn';
import type { BuildingSearchResult, BuildingSearchResultBuilding } from '@/types/building';

import { buildingRowSubtitle, buildingRowTitle, resultTitle } from './resultText';

interface GroupBuildingListProps {
  group: BuildingSearchResult;
  activeIndex: number | null;
  listboxId: string;
  onHoverIndex: (index: number) => void;
  onBack: () => void;
  onSelectBuilding: (building: BuildingSearchResultBuilding) => void;
}

export function GroupBuildingList({
  group,
  activeIndex,
  listboxId,
  onHoverIndex,
  onBack,
  onSelectBuilding,
}: GroupBuildingListProps) {
  const backRowRef = useRef<HTMLDivElement>(null);
  const [backRowHeight, setBackRowHeight] = useState(0);

  useLayoutEffect(() => {
    setBackRowHeight(backRowRef.current?.offsetHeight ?? 0);
  }, [group.id]);

  return (
    <>
      <div ref={backRowRef} className="sticky top-0 z-10 bg-surface">
        <button
          type="button"
          className="flex min-h-11 w-full items-start gap-1.5 px-3 pt-2 pb-2 text-left hover:bg-surface-muted"
          onMouseDown={(event) => event.preventDefault()}
          onClick={onBack}
        >
          <FontAwesomeIcon icon={faChevronLeft} className="mt-1 h-3 w-3 flex-none -translate-x-0.5" aria-hidden="true" />
          <span className="flex flex-col gap-0.5">
            <span className="text-body text-foreground">{resultTitle(group)}</span>
            {group.address && <span className="text-caption text-foreground-muted">{group.address}</span>}
          </span>
        </button>
        <div className="border-t border-border" />
      </div>
      <ul id={listboxId} role="listbox" className="px-1 pt-1 pb-1">
        {group.buildings.map((building, index) => (
          <li
            key={building.id}
            id={`${listboxId}-building-${index}`}
            role="option"
            aria-selected={index === activeIndex}
            style={{ scrollMarginTop: backRowHeight }}
            className={cn(
              'flex min-h-11 cursor-pointer flex-col justify-center gap-0.5 px-2 py-1.5',
              index === activeIndex && 'bg-surface-muted',
            )}
            onMouseDown={(event) => {
              event.preventDefault();
              onSelectBuilding(building);
            }}
            onMouseEnter={() => onHoverIndex(index)}
          >
            <p className="text-body text-foreground">{buildingRowTitle(building)}</p>
            {buildingRowSubtitle(building) && (
              <p className="text-caption text-foreground-muted">{buildingRowSubtitle(building)}</p>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
