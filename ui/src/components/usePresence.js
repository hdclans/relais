import { useEffect, useRef, useState } from "react";
import { rowExitMs } from "../lib/motion.js";

// Keeps a removed item on screen while it animates out, and marks a new one as entering.
// The list changes at once (the action is never held back): only its rendering lingers.
//
// Returns [{ key, item, phase, motion }], phase "present" | "enter" | "leave", in display order
// (a leaving item stays where it was). `motion` names the movement for style.css (data-motion).
//
// options:
//   animate  false while the first state loads: items appear without motion
//   initial  key => motion | false, for the first render (rows restored while another page showed)
//   ctx      any value about the surroundings, handed to enter / leave with its previous value
//   ctxKey   a string that changes when ctx does, so the previous value is always the last one seen
//   enter    (key, prevCtx, ctx) => motion | false        default "expand"
//   leave    (key, prevCtx, ctx) => motion                default "collapse"
export function usePresence(items, keyOf, { animate = true, initial, ctx, ctxKey = "", enter, leave } = {}) {
  const signature = items.map(keyOf).join("\u0000");
  const [state, setState] = useState(() => ({
    signature,
    ctx,
    ctxKey,
    tick: 0,
    list: items.map(item => {
      const key = keyOf(item);
      const motion = initial?.(key) || null;
      return { key, item, phase: motion ? "enter" : "present", motion, born: 0 };
    }),
  }));

  // Adjusting state while rendering (React's documented pattern): the new list is ready
  // in this same render, so a new row never shows a frame without its entering motion.
  let current = state;
  if (signature !== state.signature) {
    const tick = state.tick + 1;
    current = { signature, ctx, ctxKey, tick, list: animate ? merge(state, items, keyOf, ctx, tick, enter, leave) : plain(items, keyOf) };
    setState(current);
  } else if (ctxKey !== state.ctxKey) {
    current = { ...state, ctx, ctxKey };
    setState(current);
  }

  // Each change gets its own timer, so a quick series of changes never keeps an old row around longer.
  const timers = useRef(new Set());
  const pending = current.list.some(e => e.born === current.tick && e.phase !== "present");
  const { tick } = current;
  useEffect(() => {
    if (!pending) return;
    const set = timers.current;
    const timer = setTimeout(() => {
      set.delete(timer);
      setState(s => ({
        ...s,
        list: s.list
          .filter(e => !(e.phase === "leave" && e.born <= tick))
          .map(e => (e.phase === "enter" && e.born <= tick ? { ...e, phase: "present", motion: null } : e)),
      }));
    }, rowExitMs() + 20);
    set.add(timer);
  }, [pending, tick]);
  useEffect(() => {
    const set = timers.current;
    return () => set.forEach(clearTimeout);
  }, []);

  // Same keys: fresh data (a renamed file, a new time) without any motion.
  const byKey = new Map(items.map(item => [keyOf(item), item]));
  return current.list.map(e => (byKey.has(e.key) ? { ...e, item: byKey.get(e.key) } : e));
}

function plain(items, keyOf) {
  return items.map(item => ({ key: keyOf(item), item, phase: "present", motion: null, born: 0 }));
}

function merge(prev, items, keyOf, ctx, tick, enter, leave) {
  const old = new Map(prev.list.map(e => [e.key, e]));
  const next = new Set(items.map(keyOf));
  const result = items.map(item => {
    const key = keyOf(item);
    const was = old.get(key);
    if (was && was.phase !== "leave") return { ...was, item };
    const motion = enter ? enter(key, prev.ctx, ctx) : "expand";
    return { key, item, phase: motion ? "enter" : "present", motion: motion || null, born: tick };
  });
  // A leaving row goes back right after the row that preceded it, so nothing around it jumps.
  prev.list.forEach((e, i) => {
    if (next.has(e.key)) return;
    const gone = e.phase === "leave" ? e
      : { ...e, phase: "leave", motion: leave ? leave(e.key, prev.ctx, ctx) : "collapse", born: tick };
    let at = 0;
    for (let j = i - 1; j >= 0; j--) {
      const index = result.findIndex(r => r.key === prev.list[j].key);
      if (index >= 0) {
        at = index + 1;
        break;
      }
    }
    result.splice(at, 0, gone);
  });
  return result;
}
