import { useRef, useState } from "react";
import PrimaryButton from "./PrimaryButton.jsx";
import Icon from "./Icon.jsx";
import { FoldButton, FoldText, useActionsWidth, useFold } from "./Fold.jsx";
import { copyElementText, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

// One shared command with its Copy and Delete actions. `latest` is the large card at the top.
// `ghost`: the picture of a command sliding out of the latest card (see Row.jsx); it drops the
// classes the tests select, so they never match it.
export default function Clip({ clip, latest = false, ghost = false, onDelete, onCopyFailed }) {
  const pre = useRef(null);
  const [foldRef, fold] = useFold(clip.t);
  const actions = useActionsWidth();
  const [pulse, setPulse] = useState(0);

  const copy = async () => {
    if (await copyElementText(pre.current)) setPulse(n => n + 1);
    else onCopyFailed();
  };

  const classes = [ghost ? "clip-ghost" : "clip", latest && (ghost ? "clip-ghost--latest" : "clip--latest"), fold.className,
    pulse && (pulse % 2 ? "pulse-a" : "pulse-b")].filter(Boolean).join(" ");
  const small = latest ? "btn-ghost" : "btn-ghost btn-ghost--sm";

  return (
    <div className={classes}>
      <div className="clip-body">
        <FoldText fold={fold} textRef={foldRef} preRef={pre}>{clip.t}</FoldText>
        <div className="clip-actions" ref={actions}>
          {!latest && <small className="clip-time">{formatTime(clip.at)}</small>}
          <FoldButton fold={fold} className={small} size={latest ? 18 : 16} />
          <PrimaryButton onClick={copy} small={!latest} pulse={pulse}>{t("copy")}</PrimaryButton>
          <button className={small + " icon"} title={t("delete")} onClick={() => onDelete(clip.id)}><Icon name="close" size={latest ? 16 : 14} /></button>
        </div>
      </div>
    </div>
  );
}
