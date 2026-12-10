// Motion helpers. Every duration and curve is read from the tokens in web/static/style.css, so
// prefers-reduced-motion (which sets them to 1 ms there) also reaches the JavaScript-driven motion.
import { flushSync } from "react-dom";

export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

const token = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// "475ms" or ".2s" -> milliseconds.
export function duration(name) {
  const value = token(name);
  const n = parseFloat(value);
  if (!Number.isFinite(n)) return 0;
  return value.endsWith("ms") ? n : n * 1000;
}

// How long a row takes to leave: it fades, then folds (see .row[data-phase="leave"]).
export const rowExitMs = () => duration("--duration-instant") + duration("--spring-snappy-duration");

// FLIP: measure, change the layout synchronously, then slide each element from where it was
// with a transform only (compositor), on the given spring. Elements that did not move are left alone.
export function flip(elements, mutate, spring = "smooth") {
  if (reducedMotion() || !Element.prototype.animate) {
    mutate();
    return;
  }
  const before = elements.map(el => el.getBoundingClientRect());
  mutate();
  const easing = token(`--spring-${spring}`);
  const ms = duration(`--spring-${spring}-duration`);
  elements.forEach((el, i) => {
    const after = el.getBoundingClientRect();
    const dx = before[i].left - after.left;
    const dy = before[i].top - after.top;
    if (Math.abs(dx) < 1 && Math.abs(dy) < 1) return;
    const frames = [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }];
    try {
      el.animate(frames, { duration: ms, easing });
    } catch {
      el.animate(frames, { duration: ms, easing: "ease-out" });   // browser without linear() in WAAPI
    }
  });
}

// Page change through the View Transitions API where it exists: `kind` ("forward" / "back")
// picks the direction in style.css. Without it, or with reduced motion, the page just changes.
// The root keeps no snapshot (view-transition-name: none), so the animated background stays live.
export function pageTransition(update, kind) {
  if (reducedMotion() || !document.startViewTransition) {
    update();
    return;
  }
  const root = document.documentElement;
  root.dataset.transition = kind;
  let vt;
  try {
    vt = document.startViewTransition(() => flushSync(update));
  } catch {
    delete root.dataset.transition;
    update();
    return;
  }
  vt.finished.catch(() => {}).finally(() => {
    if (root.dataset.transition === kind) delete root.dataset.transition;
  });
}

// Smooth height change of one box across a state change: `capture()` before the change records its
// height, the layout effect of the caller then calls `play()` to animate from that height to the new one.
// Height is not a compositor property, so this is kept to small, short changes (a field opening in a row).
export function heightMorph(el, from) {
  if (!el || from == null || reducedMotion() || !Element.prototype.animate) return;
  const to = el.getBoundingClientRect().height;
  if (Math.abs(to - from) < 1) return;
  const frames = [{ height: `${from}px`, overflow: "clip" }, { height: `${to}px`, overflow: "clip" }];
  const ms = duration("--spring-snappy-duration");
  try {
    el.animate(frames, { duration: ms, easing: token("--spring-snappy") });
  } catch {
    el.animate(frames, { duration: ms, easing: "ease-out" });
  }
}
