// A card of the content layer. Replaces GlassPanel (liquid-glass-react): Apple keeps Liquid Glass
// for controls and navigation that float above content; content sits on opaque grouped surfaces.
export default function Surface({ children, as: Tag = "div", className, ...rest }) {
  return <Tag className={className ? "panel " + className : "panel"} {...rest}>{children}</Tag>;
}
