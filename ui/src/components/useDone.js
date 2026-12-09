import { useEffect, useState } from "react";

const DONE_MS = 1400;

// Counter-based feedback: each call replays it ("Copied" for 1.4 s, the text flashes once).
// Returns [done, count, trigger]; `count` alternates the a/b flash classes so it replays.
export function useDone() {
  const [count, setCount] = useState(0);
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (!done) return;
    const timer = setTimeout(() => setDone(false), DONE_MS);
    return () => clearTimeout(timer);
  }, [done, count]);
  const trigger = () => { setCount(n => n + 1); setDone(true); };
  return [done, count, trigger];
}
