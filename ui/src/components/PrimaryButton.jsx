// Primary action button (Send, Copy, Restore). `pulse` is a counter: each increment replays the "copied" feedback.
export default function PrimaryButton({ children, onClick, small = false, disabled = false, pulse = 0 }) {
  const classes = ["primary", small && "primary--sm", pulse && (pulse % 2 ? "pulse-a" : "pulse-b")].filter(Boolean).join(" ");
  return <button className={classes} disabled={disabled} onClick={onClick}>{children}</button>;
}
