// A command the page types in the terminal (M36: an install) ends with a marker line, so the page knows it ended and
// how: `brew install go; echo "[change-review] exit $?"` prints "[change-review] exit 0" at the end. The typed line
// itself shows `$?`, not a number, so only the printed line matches.

const MARKER = /\[change-review\] exit (\d+)/;
const KEEP = 200; // characters of output kept between chunks: a marker may come split in two

// "brew install go" -> 'brew install go; echo "[change-review] exit $?"' (POSIX shells: zsh, bash, sh).
export function withEndMarker(command: string): string {
  return `${command}; echo "[change-review] exit $?"`;
}

// The output seen so far (the tail of the last chunks, then this one) -> the exit code when the marker is in it, and
// the text to keep for the next chunk.
export function findEnd(seen: string): { code: number | null; rest: string } {
  const match = MARKER.exec(seen);
  if (match === null) {
    return { code: null, rest: seen.slice(-KEEP) };
  }
  return { code: Number(match[1]), rest: seen.slice(match.index + match[0].length) };
}
