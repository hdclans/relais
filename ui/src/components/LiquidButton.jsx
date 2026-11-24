import { useEffect, useRef } from "react";

const ZONE = 90;          // px around the button where it starts reacting
const SMOOTHING = 0.18;   // share of the remaining distance covered each frame
const ATTRACTION = 0.05;  // the face drifts 5 % of the distance towards the pointer
const PRESS_SCALE = 0.03; // scale reduction while pressed

// Pointer-following motion written straight to style.transform (no React render, compositor only).
function useMagnet(faceRef, wrapRef) {
  useEffect(() => {
    const face = faceRef.current;
    const wrap = wrapRef.current;
    const target = { x: 0, y: 0, p: 0 };
    let current = { x: 0, y: 0, p: 0 };
    let frame = 0;
    let near = false;
    let width = 1;
    let height = 1;

    const render = () => {
      const scale = 1 - current.p * PRESS_SCALE;
      face.style.transform =
        `translate3d(${(current.x * ATTRACTION).toFixed(2)}px, ${(current.y * ATTRACTION).toFixed(2)}px, 0) scale(${scale.toFixed(4)})`;
      face.style.setProperty("--mx", `${(50 + (current.x / width) * 100).toFixed(1)}%`);
      face.style.setProperty("--my", `${(50 + (current.y / height) * 100).toFixed(1)}%`);
    };

    const step = () => {
      current.x += (target.x - current.x) * SMOOTHING;
      current.y += (target.y - current.y) * SMOOTHING;
      current.p += (target.p - current.p) * 0.35;
      const settled =
        Math.abs(target.x - current.x) + Math.abs(target.y - current.y) + Math.abs(target.p - current.p) * 20 < 0.2;
      if (settled) current = { ...target };
      render();
      frame = settled ? 0 : requestAnimationFrame(step);
    };
    const animate = () => {
      if (!frame) frame = requestAnimationFrame(step);
    };

    const onMove = e => {
      const r = wrap.getBoundingClientRect();
      width = r.width;
      height = r.height;
      const dx = e.clientX - (r.left + width / 2);
      const dy = e.clientY - (r.top + height / 2);
      const edge = Math.hypot(Math.max(0, Math.abs(dx) - width / 2), Math.max(0, Math.abs(dy) - height / 2));
      const inside = edge < ZONE;
      if (!inside && !near) return;
      near = inside;
      wrap.classList.toggle("near", inside);
      const falloff = inside ? 1 - edge / ZONE : 0;
      target.x = dx * falloff;
      target.y = dy * falloff;
      animate();
    };
    const onLeaveWindow = e => {
      if (e.relatedTarget || !near) return;
      near = false;
      wrap.classList.remove("near");
      target.x = target.y = 0;
      animate();
    };
    const onPress = () => {
      target.p = 1;
      animate();
    };
    const onRelease = () => {
      if (!target.p) return;
      target.p = 0;
      animate();
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    document.addEventListener("pointerout", onLeaveWindow);
    face.addEventListener("pointerdown", onPress);
    window.addEventListener("pointerup", onRelease);
    window.addEventListener("pointercancel", onRelease);
    return () => {
      window.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerout", onLeaveWindow);
      face.removeEventListener("pointerdown", onPress);
      window.removeEventListener("pointerup", onRelease);
      window.removeEventListener("pointercancel", onRelease);
      cancelAnimationFrame(frame);
    };
  }, [faceRef, wrapRef]);
}

// Primary action button. `pulse` is a counter: each increment replays the "copied" feedback.
// `soft`: tinted instead of filled, for actions repeated on every row (the screen keeps one filled button).
// `disabled`: shown dimmed, ignores clicks and keys.
export default function LiquidButton({ children, onClick, small = false, soft = false, disabled = false, pulse = 0, title }) {
  const wrap = useRef(null);
  const face = useRef(null);
  useMagnet(face, wrap);

  const classes = ["lbtn", small && "lbtn--sm", soft && "lbtn--soft", disabled && "lbtn--disabled", pulse && (pulse % 2 ? "pulse-a" : "pulse-b")].filter(Boolean).join(" ");
  const press = () => { if (!disabled) onClick?.(); };
  const onKeyDown = e => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      press();
    }
  };

  return (
    <span ref={wrap} className={classes}>
      <span ref={face} className="lbtn-face" role="button" tabIndex={0} title={title} aria-disabled={disabled || undefined}
        onClick={press} onKeyDown={onKeyDown}>
        <span className="lbtn-label">{children}</span>
      </span>
    </span>
  );
}
