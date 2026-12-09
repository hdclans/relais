import { useRef } from "react";
import Button from "./Button.jsx";
import Icon from "./Icon.jsx";
import Row from "./Row.jsx";
import { usePresence } from "./usePresence.js";
import { useDone } from "./useDone.js";
import { fileUrl } from "../lib/api.js";
import { copyFile, copyKind, formatSize, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

const byName = f => f.n;
const statusKey = () => "status";

// Drop zone, upload progress and the list of shared files. A new file slides into the list, a deleted
// one folds away (usePresence); `animate` is false while the first state loads, `isNew` marks the files
// that came back while the "Recently deleted" page was shown, so they unfold when this list reappears.
export default function FilesPanel({ files, dragging, status, animate, isNew, onPick, onDelete, onCopyFailed }) {
  const input = useRef(null);
  const rows = usePresence(files, byName, { animate, initial: name => isNew?.(name) && "expand" });
  const statusRows = usePresence(status ? [status] : [], statusKey, { animate });

  return (
    <>
      <h2 className="section">{t("filesTitle")}</h2>
      <button className={dragging ? "drop dragging" : "drop"} onClick={() => input.current.click()}>
        <Icon name="upload" size={26} />
        <span className="drop-title">{dragging ? t("dropRelease") : t("dropHere")}</span>
        <small>{t("orClick")}</small>
      </button>
      <input ref={input} type="file" multiple hidden
        onChange={e => { onPick(e.target.files); e.target.value = ""; }} />
      {statusRows.map(e => (
        <Row key={e.key} entry={e} className="status-row">
          <p className="upload-status" role={e.phase === "leave" ? undefined : "status"}>{e.item}</p>
        </Row>
      ))}
      {rows.length > 0 && (
        <ul className="file-list rows">
          {rows.map(e => (
            <Row key={e.key} entry={e} as="li">
              <FileRow file={e.item} ghost={e.phase === "leave"} onDelete={onDelete} onCopyFailed={onCopyFailed} />
            </Row>
          ))}
        </ul>
      )}
      {!files.length && <p className="empty"><small>{t("noFiles")}</small></p>}
    </>
  );
}

// Size and time sit side by side with a gap: no separator character to read aloud.
export function FileMeta({ parts }) {
  return <span className="file-meta">{parts.filter(Boolean).map(p => <span key={p}>{p}</span>)}</span>;
}

// One shared file: download by its name; text files (and images over https) can also be copied.
function FileRow({ file, ghost, onDelete, onCopyFailed }) {
  const [copied, , flash] = useDone();
  const kind = copyKind(file.n, file.s);

  const copy = async () => {
    if (await copyFile(fileUrl(file.n), kind)) flash();
    else onCopyFailed();
  };

  return (
    <div className="file-row">
      <a href={fileUrl(file.n)} download={file.n} title={ghost ? undefined : t("download", { name: file.n })}>
        <Icon name="download" size={18} />
        <span className="file-text">
          <span className="file-name">{file.n}</span>
          <FileMeta parts={[formatSize(file.s), formatTime(file.at)]} />
        </span>
      </a>
      <div className="file-actions">
        {kind && <Button variant="tinted" small ghost={ghost} onClick={copy} done={copied} doneLabel={t("copied")}>{t("copy")}</Button>}
        <Button variant="quiet" small icon destructive ghost={ghost} title={t("delete")} onClick={() => onDelete(file.n)}>
          <Icon name="trash" size={15} />
        </Button>
      </div>
    </div>
  );
}
