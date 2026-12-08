// A ⋮ button with a menu under it. Escape or a click outside closes it, and focus goes back to the button
// (CONVENTIONS: accessible as built). The items are buttons with role="menuitem", or "menuitemradio" for a choice.
import { EllipsisVertical } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import styles from "./Menu.module.css";

export type MenuItem = {
  label: string; // "Accept all changes (2)": also the item's accessible name
  icon: ReactNode;
  disabled?: boolean;
  checked?: boolean; // set for one of a set of choices (Theme: dark): a menuitemradio with aria-checked
  separatorAfter?: boolean;
  onSelect: () => void;
};

type Props = {
  label: string; // "More actions"
  items: MenuItem[];
};

export function Menu({ label, items }: Props) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    function onPointerDown(event: PointerEvent): void {
      if (box.current !== null && !box.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        setOpen(false);
        button.current?.focus();
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    // Cleanup removes both listeners, so a second setup (StrictMode) leaves one of each.
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  function pick(item: MenuItem): void {
    setOpen(false);
    button.current?.focus();
    item.onSelect();
  }

  return (
    <div className={styles.box} ref={box}>
      <button
        ref={button}
        type="button"
        className={styles.trigger}
        aria-label={label}
        title={label}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <EllipsisVertical size={16} strokeWidth={1.75} aria-hidden="true" />
      </button>
      {open && (
        <div role="menu" aria-label={label} className={styles.menu}>
          {items.map((item) => (
            <div key={item.label}>
              <button
                type="button"
                role={item.checked === undefined ? "menuitem" : "menuitemradio"}
                aria-checked={item.checked}
                className={styles.item}
                disabled={item.disabled}
                onClick={() => pick(item)}
              >
                {item.icon}
                {item.label}
              </button>
              {item.separatorAfter && (
                <div role="separator" className={styles.separator} />
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
