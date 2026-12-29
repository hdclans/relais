import { useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { t } from "../lib/i18n.js";

// A shared picture under its name, and at full size in a dialog. Being a real <img>, it is also copied by
// the browser's own menu, the only way over plain http where pages may not write pictures to the clipboard.
// A file that is not the picture its name announces shows nothing.
export default function ImagePreview({ name, src }) {
  const dialog = useRef(null);
  const [phase, setPhase] = useState("loading");
  if (phase === "broken") return null;

  return (
    <>
      <button className="preview" data-phase={phase} title={t("enlarge")} onClick={() => dialog.current.showModal()}>
        <img src={src} alt={name} loading="lazy" decoding="async"
          onLoad={() => setPhase("shown")} onError={() => setPhase("broken")} />
      </button>
      <dialog ref={dialog} className="viewer" aria-label={name}
        onClick={e => { if (e.target === e.currentTarget) e.currentTarget.close(); }}>
        <div className="viewer-head">
          <span className="viewer-name">{name}</span>
          {!window.isSecureContext && <small>{t("copyByMenu")}</small>}
          <button className="btn-ghost btn-ghost--sm icon" title={t("close")} onClick={() => dialog.current.close()}>
            <Icon name="close" size={14} />
          </button>
        </div>
        <img src={src} alt={name} loading="lazy" />
      </dialog>
    </>
  );
}
