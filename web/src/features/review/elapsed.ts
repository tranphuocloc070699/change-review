// The run timer's text (M37): whole seconds as minutes and seconds. 12 -> "0:12", 63 -> "1:03", 3600 -> "60:00".
export function elapsed(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(whole / 60);
  const rest = whole % 60;
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

// Seconds from `startedAt` ("2026-12-18T03:15:02.120+00:00") to `now` (ms since 1970): 0 if the clocks disagree.
export function secondsSince(startedAt: string, now: number): number {
  return Math.max(0, (now - Date.parse(startedAt)) / 1000);
}
