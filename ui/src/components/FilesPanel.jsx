import { useRef } from "react";
import Icon from "./Icon.jsx";
import { fileUrl } from "../lib/api.js";
import { formatSize, formatTime } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

// Drop zone, upload progress and the list of shared files.
export default function FilesPanel({ files, dragging, status, onPick, onDelete }) {
  const input = useRef(null);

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
      {status && <p className="upload-status">{status}</p>}
      {files.length ? (
        <ul className="file-list">
          {files.map(f => <FileRow key={f.n} file={f} onDelete={onDelete} />)}
        </ul>
      ) : (
        <p className="empty"><small>{t("noFiles")}</small></p>
      )}
    </>
  );
}

// One shared file: download it by its name, or delete it.
function FileRow({ file, onDelete }) {
  return (
    <li>
      <a href={fileUrl(file.n)} download={file.n} title={t("download", { name: file.n })}>
        <Icon name="download" size={16} />
        <span className="file-text">
          <span className="file-name">{file.n}</span>
          <small>{[formatSize(file.s), file.at ? formatTime(file.at) : file.ts].filter(Boolean).join(" · ")}</small>
        </span>
      </a>
      <div className="file-actions">
        <button className="btn-ghost btn-ghost--sm" title={t("delete")} onClick={() => onDelete(file.n)}>✕</button>
      </div>
    </li>
  );
}
