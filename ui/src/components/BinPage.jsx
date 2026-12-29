import { useLayoutEffect, useRef, useState } from "react";
import GlassPanel from "./GlassPanel.jsx";
import Icon from "./Icon.jsx";
import PrimaryButton from "./PrimaryButton.jsx";
import Row from "./Row.jsx";
import { usePresence } from "./usePresence.js";
import { heightMorph } from "../lib/motion.js";
import { FoldButton, FoldText, useActionsWidth, useFold } from "./Fold.jsx";
import { formatSize, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

const SMALL = "btn-ghost btn-ghost--sm";
const byId = e => e.id;

// Everything deleted in the last 10 minutes, laid out like the main screen: commands on the
// left, files on the right, the main action (Restore) as the pink button where Copy usually is.
// Restored or purged entries fade and fold away; new deletions unfold at the top.
export default function BinPage({ entries, animate, onBack, onRestore, onRestoreAll, onPurge }) {
  const clips = entries.filter(e => e.k === "clip");
  const files = entries.filter(e => e.k === "file");
  const clipRows = usePresence(clips, byId, { animate });
  const fileRows = usePresence(files, byId, { animate });
  return (
    <>
      <div className="bin-head">
        <button className="back" onClick={onBack}>
          <Icon name="back" size={20} /> {t("back")}
        </button>
        <h2 className="bin-title">{t("binTitle")} <span className="timestamp">{t("binWindow")}</span></h2>
        {entries.length > 0 && (
          <button className="btn-ghost restore-all" onClick={onRestoreAll}>
            <Icon name="history" size={16} /> {t("restoreAll")}
          </button>
        )}
      </div>
      <div className="columns">
        <section className="col-commands">
          <GlassPanel>
            <h3>{t("binCommands")}</h3>
            {clipRows.length > 0 && (
              <div className="rows">
                {clipRows.map(r => (
                  <Row key={r.key} entry={r}>
                    <BinClip entry={r.item} ghost={r.phase === "leave"} onRestore={onRestore} onPurge={onPurge} />
                  </Row>
                ))}
              </div>
            )}
            {!clips.length && <small>{t("empty")}</small>}
          </GlassPanel>
        </section>
        <section className="col-files">
          <GlassPanel>
            <h3>{t("filesTitle")}</h3>
            {fileRows.length > 0 && (
              <ul className="file-list rows">
                {fileRows.map(r => (
                  <Row key={r.key} as="li" entry={r}>
                    <BinFile entry={r.item} ghost={r.phase === "leave"} onRestore={onRestore} onPurge={onPurge} />
                  </Row>
                ))}
              </ul>
            )}
            {!files.length && <p className="empty"><small>{t("noFiles")}</small></p>}
          </GlassPanel>
        </section>
      </div>
    </>
  );
}

// A deleted command. Editing swaps the text for a field of the same size and the pencil for
// Cancel, so Restore and Delete stay in place; Restore then brings the edited text back as the latest command.
// The switch is animated: the box eases to its new height and the swapped controls fade in.
function BinClip({ entry, ghost = false, onRestore, onPurge }) {
  const [draft, setDraftState] = useState(null);
  const editing = draft !== null;
  const box = useRef(null);
  const from = useRef(null);
  const [switched, setSwitched] = useState(false);
  const setDraft = value => {
    if ((value === null) !== (draft === null)) {
      from.current = box.current?.getBoundingClientRect().height;
      setSwitched(true);
    }
    setDraftState(value);
  };
  useLayoutEffect(() => {
    heightMorph(box.current, from.current);
    from.current = null;
  }, [editing]);
  const swapIn = switched ? " swap-in" : "";
  const [foldRef, fold] = useFold(entry.t, !editing);
  const actions = useActionsWidth();
  // An emptied field cannot be restored: the command would come back unchanged.
  const blank = editing && !draft.trim();
  const restore = () => { if (!blank) onRestore(entry.id, editing ? draft : undefined); };

  return (
    <div className={[ghost ? "clip-ghost" : "clip", !ghost && "bin-entry", editing ? "editing" : fold.className].filter(Boolean).join(" ")}>
      <div className="clip-body" ref={box}>
        {editing ? (
          <textarea className={swapIn || undefined} value={draft} autoFocus spellCheck={false} aria-label={t("edit")}
            rows={Math.min(10, Math.max(2, draft.split("\n").length))}
            onChange={e => setDraft(e.target.value)}
            onKeyDown={e => {
              if (e.key === "Enter" && e.ctrlKey) { e.preventDefault(); restore(); }
              if (e.key === "Escape") setDraft(null);
            }} />
        ) : <FoldText fold={fold} textRef={foldRef} className={swapIn || undefined}>{entry.t}</FoldText>}
        <div className="clip-actions" ref={actions}>
          <small className="clip-time">{t("deletedAt", { time: formatTime(entry.at) })}</small>
          {editing ? (
            <button className={SMALL + swapIn} onClick={() => setDraft(null)}>{t("cancel")}</button>
          ) : (
            <>
              <FoldButton fold={fold} className={SMALL + swapIn} />
              <button className={SMALL + " icon" + swapIn} title={t("edit")} onClick={() => setDraft(entry.t)}>
                <Icon name="edit" size={14} />
              </button>
            </>
          )}
          <PrimaryButton small disabled={blank} onClick={restore}>{t("restore")}</PrimaryButton>
          <button className={SMALL + " icon"} title={t("purge")} onClick={() => onPurge(entry.id)}><Icon name="close" size={14} /></button>
        </div>
      </div>
    </div>
  );
}

function BinFile({ entry, ghost = false, onRestore, onPurge }) {
  return (
    <div className={ghost ? "bin-file" : "bin-entry bin-file"}>
      <span className="bin-file-name">
        <Icon name="file" size={16} />
        <span className="file-text">
          <span className="file-name">{entry.n}</span>
          <small>{formatSize(entry.s)}, {t("deletedAt", { time: formatTime(entry.at) })}</small>
        </span>
      </span>
      <div className="file-actions">
        <PrimaryButton small onClick={() => onRestore(entry.id)}>{t("restore")}</PrimaryButton>
        <button className={SMALL + " icon"} title={t("purge")} onClick={() => onPurge(entry.id)}><Icon name="close" size={14} /></button>
      </div>
    </div>
  );
}
