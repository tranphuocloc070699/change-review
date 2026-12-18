// A line of text with each https link made a real link that opens in a new tab: the run panel's hints (M33) and the
// install dialog's "Homebrew is needed first: https://brew.sh" (M36).
const LINK = /(https:\/\/\S+)/; // "https://rustup.rs" inside "Install it: https://rustup.rs"

export function Linked({ text }: { text: string }) {
  const parts = text.split(LINK);
  return (
    <>
      {parts.map((part, place) =>
        LINK.test(part) ? (
          <a key={place} href={part} target="_blank" rel="noreferrer">
            {part}
          </a>
        ) : (
          <span key={place}>{part}</span>
        ),
      )}
    </>
  );
}
