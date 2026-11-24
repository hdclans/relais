import { useState } from "react";
import GlassPanel from "./GlassPanel.jsx";
import Icon from "./Icon.jsx";
import LiquidButton from "./LiquidButton.jsx";
import { FoldButton, FoldText, useActionsWidth, useFold } from "./Fold.jsx";
import { formatSize, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

const SMALL = "btn-ghost btn-ghost--sm";

// Everything deleted in the last 10 minutes, laid out like the main screen: commands on the
// left, files on the right, the main action (Restore) as the pink button where Copy usually is.
export default function BinPage({ entries, onBack, onRestore, onRestoreAll, onPurge }) {
  const clips = entries.filter(e => e.k === "clip");
  const files = entries.filter(e => e.k === "file");
  return (
    <>
      <GlassPanel>
        <div className="bin-head">
          <button className="back" onClick={onBack}>
            <Icon name="back" size={20} /> {t("back")}
          </button>
          <h2 className="bin-title">{t("binTitle")}<span className="timestamp"> · {t("binWindow")}</span></h2>
          {entries.length > 0 && (
            <button className="btn-ghost restore-all" onClick={onRestoreAll}>
              <Icon name="history" size={16} /> {t("restoreAll")}
            </button>
          )}
        </div>
      </GlassPanel>
      <div className="columns">
        <section className="col-commands">
          <GlassPanel>
            <h3>{t("binCommands")}</h3>
            {clips.length
              ? clips.map(e => <BinClip key={e.id} entry={e} onRestore={onRestore} onPurge={onPurge} />)
              : <small>{t("empty")}</small>}
          </GlassPanel>
        </section>
        <section className="col-files">
          <GlassPanel>
            <h3>{t("filesTitle")}</h3>
            {files.length ? (
              <ul className="file-list">
                {files.map(e => <BinFile key={e.id} entry={e} onRestore={onRestore} onPurge={onPurge} />)}
              </ul>
            ) : <p className="empty"><small>{t("noFiles")}</small></p>}
          </GlassPanel>
        </section>
      </div>
    </>
  );
}

// A deleted command. Editing swaps the text for a field of the same size and the pencil for
// Cancel, so Restore and Delete stay in place; Restore then brings the edited text back as the latest command.
function BinClip({ entry, onRestore, onPurge }) {
  const [draft, setDraft] = useState(null);
  const editing = draft !== null;
  const [foldRef, fold] = useFold(entry.t, !editing);
  const actions = useActionsWidth();
  // An emptied field cannot be restored: the command would come back unchanged.
  const blank = editing && !draft.trim();
  const restore = () => { if (!blank) onRestore(entry.id, editing ? draft : undefined); };

  return (
    <div className={["clip", "bin-entry", editing ? "editing" : fold.className].filter(Boolean).join(" ")}>
      <div className="clip-body">
        {editing ? (
          <textarea value={draft} autoFocus spellCheck={false} aria-label={t("edit")}
            rows={Math.min(10, Math.max(2, draft.split("\n").length))}
            onChange={e => setDraft(e.target.value)}
            onKeyDown={e => {
              if (e.key === "Enter" && e.ctrlKey) { e.preventDefault(); restore(); }
              if (e.key === "Escape") setDraft(null);
            }} />
        ) : <FoldText fold={fold} textRef={foldRef}>{entry.t}</FoldText>}
        <div className="clip-actions" ref={actions}>
          <small className="clip-time">{t("deletedAt", { time: formatTime(entry.at) })}</small>
          {editing ? (
            <button className={SMALL} onClick={() => setDraft(null)}>{t("cancel")}</button>
          ) : (
            <>
              <FoldButton fold={fold} className={SMALL} />
              <button className={SMALL + " icon"} title={t("edit")} onClick={() => setDraft(entry.t)}>
                <Icon name="edit" size={14} />
              </button>
            </>
          )}
          <LiquidButton small disabled={blank} onClick={restore}>{t("restore")}</LiquidButton>
          <button className={SMALL} title={t("purge")} onClick={() => onPurge(entry.id)}>✕</button>
        </div>
      </div>
    </div>
  );
}

function BinFile({ entry, onRestore, onPurge }) {
  return (
    <li className="bin-entry bin-file">
      <span className="bin-file-name">
        <Icon name="file" size={16} />
        <span className="file-text">
          <span className="file-name">{entry.n}</span>
          <small>{[formatSize(entry.s), t("deletedAt", { time: formatTime(entry.at) })].join(" · ")}</small>
        </span>
      </span>
      <div className="file-actions">
        <LiquidButton small onClick={() => onRestore(entry.id)}>{t("restore")}</LiquidButton>
        <button className={SMALL} title={t("purge")} onClick={() => onPurge(entry.id)}>✕</button>
      </div>
    </li>
  );
}
