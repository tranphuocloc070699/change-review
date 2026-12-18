// The change picker (M28, M32): the header's avatar and title are one button (like Linear's title menu), with the
// range ("004 → 005") in grey under it. It opens a rail, one line of dots from Unchecked on top, the photos newest
// first, to All my changes at the bottom; each row shows the choice's avatar (PickAvatar) and title. App.tsx shows it
// only when there are two or more choices.
//
// `face` is the avatar and the <h1> (ReviewHeader). A heading can't go inside a <button>, so the button is a clear
// layer over the face: the title stays a heading, and the button keeps its name "Change".
//
// It is a select-only combobox (WAI-ARIA APG): the focus stays on the button; ↑ ↓ move the active row
// (aria-activedescendant), ↵ or Space picks it, Esc closes; a click outside closes too.
import { Check, ChevronDown } from "lucide-react";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import type { PicksView } from "../../api/client";
import { PickAvatar } from "./PickAvatar";
import styles from "./ChangePicker.module.css";

type Props = {
  picks: PicksView; // {picks: [{id: "new", ...}, {id: "005", ...}, {id: "all", ...}], current: "005"}
  onPick: (id: string) => void;
  error: string | null;
  face: ReactNode; // the avatar and the title, drawn under the clear button
};

export function ChangePicker({ picks, onPick, error, face }: Props) {
  const listId = useId();
  const box = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0); // the row ↵ would pick: 1 = the second row
  const choices = picks.picks;
  const currentIndex = Math.max(
    0,
    choices.findIndex((choice) => choice.id === picks.current),
  );
  const current = choices[currentIndex];

  useEffect(() => {
    if (!open) {
      return;
    }
    function onPointerDown(event: PointerEvent): void {
      if (box.current !== null && !box.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    // Cleanup removes the listener, so a second setup (StrictMode) leaves one.
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  function show(): void {
    setActive(currentIndex); // it opens on the row in use
    setOpen(true);
  }

  function choose(index: number): void {
    const choice = choices[index];
    setOpen(false);
    if (choice !== undefined && choice.id !== picks.current) {
      onPick(choice.id);
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLButtonElement>): void {
    const last = choices.length - 1;
    if (!open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
        event.preventDefault(); // Enter and Space would also click the button
        show();
      }
      return;
    }
    const moves: Record<string, number> = {
      ArrowDown: Math.min(active + 1, last),
      ArrowUp: Math.max(active - 1, 0),
      Home: 0,
      End: last,
    };
    const next = moves[event.key];
    if (next !== undefined) {
      event.preventDefault();
      setActive(next);
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      choose(active);
    } else if (event.key === "Escape" || event.key === "Tab") {
      setOpen(false);
    }
  }

  return (
    <div className={styles.picker} ref={box}>
      <div className={styles.block} data-open={open}>
        {face}
        <ChevronDown
          className={styles.chevron}
          size={16}
          strokeWidth={1.75}
          aria-hidden="true"
        />
        <button
          type="button"
          role="combobox"
          aria-label="Change"
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-controls={listId}
          aria-activedescendant={open ? `${listId}-${active}` : undefined}
          className={styles.trigger}
          onClick={() => (open ? setOpen(false) : show())}
          onKeyDown={onKeyDown}
        />
      </div>
      {/* keyed: a new range fades in (--fade-in) */}
      <span key={current?.range} className={styles.range}>
        {current?.range}
      </span>
      {open && (
        // mousedown: keep the focus on the button, where the keyboard works
        <ul
          role="listbox"
          id={listId}
          aria-label="Change"
          className={styles.rail}
          onMouseDown={(event) => event.preventDefault()}
        >
          {choices.map((choice, index) => (
            <li
              key={choice.id}
              id={`${listId}-${index}`}
              role="option"
              aria-label={choice.label}
              aria-selected={choice.id === picks.current}
              data-active={index === active}
              className={styles.row}
              onMouseEnter={() => setActive(index)}
              onClick={() => choose(index)}
            >
              <span className={styles.pin} data-kind={choice.id} />
              <PickAvatar id={choice.id} decorative />
              <span className={styles.text}>
                <span className={styles.title}>{choice.title}</span>
                {choice.line !== null && (
                  <span className={styles.line}>{choice.line}</span>
                )}
              </span>
              <Check
                className={styles.check}
                size={16}
                strokeWidth={1.75}
                aria-hidden="true"
              />
            </li>
          ))}
          <li role="presentation" className={styles.foot}>
            ↑↓ move · ↵ pick · esc close
          </li>
        </ul>
      )}
      {error !== null && (
        <span role="alert" className={styles.error}>
          {error}
        </span>
      )}
    </div>
  );
}
