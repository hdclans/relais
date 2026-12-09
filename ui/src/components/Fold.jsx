import { useEffect, useLayoutEffect, useRef, useState } from "react";
import Button from "./Button.jsx";
import Icon from "./Icon.jsx";
import { duration } from "../lib/motion.js";
import { t } from "../lib/i18n.js";

// A command longer than one line shows its first line only, until it is clicked or unfolded.
// The clipping sits on an inner span, so Copy still reads the whole <pre>.
// `enabled` false while the text is not shown (being edited): measured again once it is back.
// The span's height animates (interpolate-size in style.css). Folding goes through "closing":
// the text keeps wrapping while the box shrinks to one line, then turns into the ellipsis line.
export function useFold(text, enabled = true) {
  const ref = useRef(null);
  const [phase, setPhase] = useState("closed");   // "closed" | "open" | "closing"
  const [long, setLong] = useState(false);

  // Measured while folded: does the text go beyond its single line?
  useLayoutEffect(() => {
    if (phase !== "closed" || !enabled) return;
    const el = ref.current;
    const measure = () => setLong(el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [text, phase, enabled]);

  useEffect(() => {
    if (phase !== "closing") return;
    const timer = setTimeout(() => setPhase("closed"), duration("--spring-snappy-duration"));
    return () => clearTimeout(timer);
  }, [phase]);

  const open = phase === "open";
  const setOpen = update => setPhase(p => {
    const wanted = typeof update === "function" ? update(p === "open") : update;
    if (wanted) return "open";
    return p === "open" ? "closing" : p;
  });
  // The ref goes apart from the state, so rendering never reads a ref.
  return [ref, { open, phase, setOpen, long, className: long ? (phase === "closed" ? "clip--folded" : "clip--open") : null }];
}

export function FoldText({ fold, textRef, preRef, children }) {
  return (
    <pre ref={preRef} onClick={() => fold.long && !fold.open && fold.setOpen(true)}>
      <span ref={textRef} className={{ closed: "one-line", closing: "fold-closing" }[fold.phase]}>{children}</span>
    </pre>
  );
}

export function FoldButton({ fold, small = false, ghost = false }) {
  if (!fold.long) return null;
  return (
    <Button variant="quiet" small={small} icon ghost={ghost} className="fold" title={t(fold.open ? "fold" : "unfold")} aria-expanded={fold.open}
      onClick={() => fold.setOpen(on => !on)}>
      <Icon name="chevron" size={small ? 15 : 18} />
    </Button>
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
