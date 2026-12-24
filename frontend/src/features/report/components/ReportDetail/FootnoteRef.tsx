interface FootnoteRefProps {
  number: number | null;
}

function handleJumpToFootnote(number: number) {
  const item = document.getElementById(`footnote-${number}`);
  item?.scrollIntoView({ block: 'nearest' });
  item?.querySelector('button')?.focus();
}

export function FootnoteRef({ number }: FootnoteRefProps) {
  if (number === null) return null;

  return (
    <>
      {'\u2060'}
      <sup className="ml-px">
        <a
          href={`#footnote-${number}`}
          id={`footnote-ref-${number}`}
          aria-label={`근거 ${number}`}
          className="align-super text-[12px] leading-none font-semibold text-primary hover:underline"
          onClick={(event) => {
            event.preventDefault();
            handleJumpToFootnote(number);
          }}
        >
          {number}
        </a>
      </sup>
    </>
  );
}
