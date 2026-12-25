// One row of an animated list (see usePresence.js). The outer box folds or unfolds its height with
// grid-template-rows, the inner box carries the slide and the fade. A leaving row is inert and
// hidden from assistive technology: it is only a picture of what was there, gone a moment later.
export default function Row({ entry, as: Tag = "div", className, children }) {
  const leaving = entry.phase === "leave";
  return (
    <Tag className={className ? "row " + className : "row"}
      data-phase={entry.phase === "present" ? undefined : entry.phase}
      data-motion={entry.motion ?? undefined}
      inert={leaving || undefined} aria-hidden={leaving || undefined}>
      <div className="row-inner">{children}</div>
    </Tag>
  );
}
