import { useState } from "react";
import Surface from "./Surface.jsx";
import Button from "./Button.jsx";
import Icon from "./Icon.jsx";
import Row from "./Row.jsx";
import { usePresence } from "./usePresence.js";
import { FileMeta } from "./FilesPanel.jsx";
import { FoldButton, FoldText, useActionsWidth, useFold } from "./Fold.jsx";
import { formatSize, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

const byId = e => e.id;

// Everything deleted in the last 10 minutes, laid out like the main screen: commands on the
// left, files on the right. Restore is the row's tinted action, where Copy usually is.
// A restored or purged entry folds away; one deleted from another page meanwhile unfolds.
export default function BinPage({ entries, animate, onBack, onRestore, onRestoreAll, onPurge }) {
  const clips = entries.filter(e => e.k === "clip");
  const files = entries.filter(e => e.k === "file");
  const clipRows = usePresence(clips, byId, { animate });
  const fileRows = usePresence(files, byId, { animate });
  return (
    <>
      <Surface>
        <div className="bin-head">
          <Button variant="quiet" icon className="back glass glass--interactive" title={t("back")} onClick={onBack}>
            <Icon name="back" size={22} />
          </Button>
          <div>
            <h2 className="bin-title">{t("binTitle")}</h2>
            <p className="bin-subtitle">{t("binWindow")}</p>
          </div>
          {entries.length > 0 && (
            <Button variant="gray" className="restore-all" onClick={onRestoreAll}>
              <Icon name="restore" size={16} /> {t("restoreAll")}
            </Button>
          )}
        </div>
      </Surface>
      <div className="columns">
        <section className="col-commands">
          <Surface>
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
            {!clips.length && <small className="empty-note">{t("empty")}</small>}
          </Surface>
        </section>
        <section className="col-files">
          <Surface>
            <h3>{t("filesTitle")}</h3>
            {fileRows.length > 0 && (
              <ul className="file-list rows">
                {fileRows.map(r => (
                  <Row key={r.key} entry={r} as="li" className={r.phase === "leave" ? undefined : "bin-entry bin-file"}>
                    <BinFile entry={r.item} ghost={r.phase === "leave"} onRestore={onRestore} onPurge={onPurge} />
                  </Row>
                ))}
              </ul>
            )}
            {!files.length && <p className="empty"><small>{t("noFiles")}</small></p>}
          </Surface>
        </section>
      </div>
    </>
  );
}

// A deleted command. Editing swaps the text for a field of the same size and the pencil for
// Cancel, so Restore and Delete stay in place; Restore then brings the edited text back as the latest command.
function BinClip({ entry, ghost, onRestore, onPurge }) {
  const [draft, setDraft] = useState(null);
  const editing = draft !== null;
  const [foldRef, fold] = useFold(entry.t, !editing);
  const actions = useActionsWidth();
  // An emptied field cannot be restored: the command would come back unchanged.
  const blank = editing && !draft.trim();
  const restore = () => { if (!blank) onRestore(entry.id, editing ? draft : undefined); };

  return (
    <div className={[ghost ? "clip-ghost" : "clip bin-entry", "bin-clip", editing ? "editing" : fold.className].filter(Boolean).join(" ")}>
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
            <Button variant="quiet" small onClick={() => setDraft(null)}>{t("cancel")}</Button>
          ) : (
            <>
              <FoldButton fold={fold} small ghost={ghost} />
              <Button variant="quiet" small icon ghost={ghost} className="icon" title={t("edit")} onClick={() => setDraft(entry.t)}>
                <Icon name="edit" size={15} />
              </Button>
            </>
          )}
          <Button variant="tinted" small ghost={ghost} disabled={blank} onClick={restore}>{t("restore")}</Button>
          <Button variant="quiet" small icon destructive ghost={ghost} title={t("purge")} onClick={() => onPurge(entry.id)}>
            <Icon name="trash" size={15} />
          </Button>
        </div>
      </div>
    </div>
  );
}

function BinFile({ entry, ghost, onRestore, onPurge }) {
  return (
    <div className="file-row">
      <span className="bin-file-name">
        <Icon name="file" size={18} />
        <span className="file-text">
          <span className="file-name">{entry.n}</span>
          <FileMeta parts={[formatSize(entry.s), t("deletedAt", { time: formatTime(entry.at) })]} />
        </span>
      </span>
      <div className="file-actions">
        <Button variant="tinted" small ghost={ghost} onClick={() => onRestore(entry.id)}>{t("restore")}</Button>
        <Button variant="quiet" small icon destructive ghost={ghost} title={t("purge")} onClick={() => onPurge(entry.id)}>
          <Icon name="trash" size={15} />
        </Button>
      </div>
    </div>
  );
}
