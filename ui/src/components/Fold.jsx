import { useLayoutEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { t } from "../lib/i18n.js";

// A command longer than one line shows its first line only, until it is clicked or unfolded.
// The clipping sits on an inner span, so Copy still reads the whole <pre>.
// `enabled` false while the text is not shown (being edited): measured again once it is back.
export function useFold(text, enabled = true) {
  const ref = useRef(null);
  const [open, setOpen] = useState(false);
  const [long, setLong] = useState(false);

  // Measured while folded: does the text go beyond its single line?
  useLayoutEffect(() => {
    if (open || !enabled) return;
    const el = ref.current;
    const measure = () => setLong(el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [text, open, enabled]);

  // The ref goes apart from the state, so rendering never reads a ref.
  return [ref, { open, setOpen, long, className: long ? (open ? "clip--open" : "clip--folded") : null }];
}

export function FoldText({ fold, textRef, preRef, children }) {
  return (
    <pre ref={preRef} onClick={() => fold.long && !fold.open && fold.setOpen(true)}>
      <span ref={textRef} className={fold.open ? undefined : "one-line"}>{children}</span>
    </pre>
  );
}

export function FoldButton({ fold, className, size = 16 }) {
  if (!fold.long) return null;
  return (
    <button className={className + " fold"} title={t(fold.open ? "fold" : "unfold")} aria-expanded={fold.open}
      onClick={() => fold.setOpen(on => !on)}>
      <Icon name="chevron" size={size} />
    </button>
  );
}

// Ref for a row of actions laid over a text box: their width is kept in --actions on the parent,
// so the text stops before the buttons whatever they are (time, fold, copy, edit...).
export function useActionsWidth() {
  const ref = useRef(null);
  useLayoutEffect(() => {
    const el = ref.current;
    const set = () => el.parentElement.style.setProperty("--actions", el.offsetWidth + "px");
    set();
    const observer = new ResizeObserver(set);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return ref;
}
