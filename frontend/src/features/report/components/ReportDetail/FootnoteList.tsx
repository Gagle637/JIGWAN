import type { ReportFootnote } from '@/features/report/buildFootnotes';

interface FootnoteListProps {
  footnotes: ReportFootnote[];
}

function handleJumpToRef(number: number) {
  const ref = document.getElementById(`footnote-ref-${number}`);
  ref?.scrollIntoView({ block: 'center' });
  ref?.focus();
}

export function FootnoteList({ footnotes }: FootnoteListProps) {
  if (footnotes.length === 0) return null;

  return (
    <ol className="mt-10 space-y-1 border-t border-border pt-4 pl-5 text-label text-foreground-muted">
      {footnotes.map((footnote) => (
        <li key={footnote.number} id={`footnote-${footnote.number}`} className="flex items-start justify-between gap-2">
          <span>{footnote.number}. {footnote.text}</span>
          <button
            type="button"
            aria-label="본문으로 돌아가기"
            className="shrink-0 text-primary hover:underline"
            onClick={() => handleJumpToRef(footnote.number)}
          >
            본문으로
          </button>
        </li>
      ))}
    </ol>
  );
}
