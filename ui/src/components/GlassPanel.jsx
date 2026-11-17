import { useLayoutEffect, useRef } from "react";
import LiquidGlass from "liquid-glass-react";

const STILL = { x: 0, y: 0 };

// Card rendered with liquid-glass-react. Layout and performance overrides live in style.css (.panel).
// The pointer position is held constant so rim highlights stay fixed and nothing re-renders on mouse move.
export default function GlassPanel({ children, padding = 18, radius = 18 }) {
  const ref = useRef(null);

  // LiquidGlass only re-measures its layers on window resize: notify it when the panel changes size.
  useLayoutEffect(() => {
    let frame = 0;
    const observer = new ResizeObserver(() => {
      if (!frame) {
        frame = requestAnimationFrame(() => {
          frame = 0;
          window.dispatchEvent(new Event("resize"));
        });
      }
    });
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div ref={ref} className="panel">
      <LiquidGlass
        style={{ position: "absolute", top: "50%", left: "50%" }}
        cornerRadius={radius}
        padding={`${padding}px`}
        elasticity={0}
        globalMousePos={STILL}
        mouseOffset={STILL}
      >
        <div className="panel-body">{children}</div>
      </LiquidGlass>
    </div>
  );
}
