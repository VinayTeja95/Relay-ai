/** Shows a message with each evidence quote marked where it appears. */
export function HighlightedText({ text, quotes }: { text: string; quotes: string[] }) {
  const ranges = quotes
    .map((quote) => ({ start: text.indexOf(quote), end: text.indexOf(quote) + quote.length }))
    .filter((range) => range.start >= 0)
    .sort((a, b) => a.start - b.start);
  const parts = [];
  let position = 0;
  for (const { start, end } of ranges) {
    if (end <= position) continue; // already covered by an overlapping quote
    const from = Math.max(start, position);
    parts.push(text.slice(position, from), <mark key={from}>{text.slice(from, end)}</mark>);
    position = end;
  }
  parts.push(text.slice(position));
  return <p className="source-text">{parts}</p>;
}
