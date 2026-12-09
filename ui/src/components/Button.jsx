// Buttons of the interface. Plain CSS, real <button> elements (keyboard, forms, screen readers).
// variant: "prominent" = the one filled action of a screen area, "tinted" = the same action repeated
// on rows, "gray" / "quiet" / "plain" for the rest. Sizes follow the iOS 27 kit: `small` 28 px,
// default 34 px, `large` 50 px. Disabled stays focusable and is announced: aria-disabled, clicks ignored.
// `doneLabel`: both labels share one grid cell, so the button keeps its width and `done` cross-fades
// to a check and that label (copy feedback), then back.
// The "lbtn lbtn-face" classes on prominent and tinted buttons keep the e2e selectors working.
// `ghost`: the button is part of the picture of a row that is leaving (inert, hidden from assistive
// technology): it drops those classes and its title, so nothing can mistake it for a live button.
import Icon from "./Icon.jsx";

export default function Button({ children, onClick, variant = "gray", small = false, large = false, icon = false, destructive = false,
  disabled = false, done = false, doneLabel, ghost = false, title, className, type = "button", ...rest }) {
  const primary = !ghost && (variant === "prominent" || variant === "tinted");
  const classes = ["ui-btn", `ui-btn--${variant}`, small && "ui-btn--sm", large && "ui-btn--lg", icon && "ui-btn--icon", destructive && "destructive",
    done && "is-done", primary && "lbtn lbtn-face", className].filter(Boolean).join(" ");
  return (
    <button type={type} className={classes} title={ghost ? undefined : title} aria-label={icon && !ghost ? title : undefined}
      aria-disabled={disabled || undefined} onClick={e => { if (!disabled) onClick?.(e); }} {...rest}>
      {doneLabel === undefined ? children : (
        <span className="ui-btn-swap">
          <span className="ui-btn-face" aria-hidden={done || undefined}>{children}</span>
          <span className="ui-btn-face ui-btn-done" aria-hidden={!done || undefined}>
            <Icon name="check" size={small ? 14 : 16} />{doneLabel}
          </span>
        </span>
      )}
    </button>
  );
}
