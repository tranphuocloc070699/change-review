// "Accept all changes (N)" from the ⋮ menu: Accept each open step, one POST after another. Each answer carries the
// new version, which the next POST sends (PLAN M4). The first refusal stops the loop and is thrown to the caller.
export async function acceptAll(
  ids: string[],
  accept: (id: string) => Promise<unknown>,
): Promise<number> {
  let done = 0;
  for (const id of ids) {
    await accept(id);
    done += 1;
  }
  return done;
}
