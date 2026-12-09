import { useRef } from "react";
import Button from "./Button.jsx";
import Icon from "./Icon.jsx";
import { FoldButton, FoldText, useActionsWidth, useFold } from "./Fold.jsx";
import { useDone } from "./useDone.js";
import { copyElementText, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

// One shared command. `latest`: the large card at the top, whose Copy is the area's filled button.
// Older commands repeat Copy as a tinted button; fold and delete are quiet icons.
// `ghost`: the picture of a command that is leaving (deleted, or moved between the latest card and
// the history). It keeps its look (clip--big) but drops the classes that name a live command.
export default function Clip({ clip, latest = false, ghost = false, onDelete, onCopyFailed }) {
  const pre = useRef(null);
  const [foldRef, fold] = useFold(clip.t);
  const actions = useActionsWidth();
  const [copied, pulse, flash] = useDone();

  const copy = async () => {
    if (await copyElementText(pre.current)) flash();
    else onCopyFailed();
  };

  const classes = [ghost ? "clip-ghost" : "clip", latest && !ghost && "clip--latest", latest && "clip--big", fold.className,
    pulse && (pulse % 2 ? "pulse-a" : "pulse-b")].filter(Boolean).join(" ");

  return (
    <div className={classes}>
      <div className="clip-body">
        <FoldText fold={fold} textRef={foldRef} preRef={pre}>{clip.t}</FoldText>
        <div className="clip-actions" ref={actions}>
          {!latest && <small className="clip-time">{formatTime(clip.at)}</small>}
          <FoldButton fold={fold} small={!latest} ghost={ghost} />
          <Button variant={latest ? "prominent" : "tinted"} small={!latest} ghost={ghost} onClick={copy} done={copied} doneLabel={t("copied")}>
            {t("copy")}
          </Button>
          <Button variant="quiet" small={!latest} icon destructive ghost={ghost} title={t("delete")} onClick={() => onDelete(clip.id)}>
            <Icon name="trash" size={latest ? 17 : 15} />
          </Button>
        </div>
      </div>
    </div>
  );
}
