import { useRef, useState } from "react";
import Icon from "./Icon.jsx";
import ImagePreview from "./ImagePreview.jsx";
import PrimaryButton from "./PrimaryButton.jsx";
import Row from "./Row.jsx";
import { usePresence } from "./usePresence.js";
import { fileUrl } from "../lib/api.js";
import { copyFile, copyKind, formatSize, formatTime, hasPreview } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

const byName = f => f.n;

// Drop zone, upload progress and the list of shared files. A new file unfolds in the list,
// a deleted one fades and folds away.
export default function FilesPanel({ files, animate, dragging, status, onPick, onDelete, onCopyFailed }) {
  const input = useRef(null);
  const rows = usePresence(files, byName, { animate });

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
      {rows.length ? (
        <ul className="file-list rows">
          {rows.map(e => (
            <Row key={e.key} as="li" entry={e}>
              <FileRow file={e.item} onDelete={onDelete} onCopyFailed={onCopyFailed} />
            </Row>
          ))}
        </ul>
      ) : (
        <p className="empty"><small>{t("noFiles")}</small></p>
      )}
    </>
  );
}

// One shared file: download by its name; text files (and images over https) can also be copied.
// The time in the address of a preview tells a new picture from an older one of the same name.
function FileRow({ file, onDelete, onCopyFailed }) {
  const [pulse, setPulse] = useState(0);
  const kind = copyKind(file.n, file.s);

  const copy = async () => {
    if (await copyFile(fileUrl(file.n), kind)) setPulse(n => n + 1);
    else onCopyFailed();
  };

  return (
    <div className="file">
      <a href={fileUrl(file.n)} download={file.n} title={t("download", { name: file.n })}>
        <Icon name="download" size={16} />
        <span className="file-text">
          <span className="file-name">{file.n}</span>
          <small>{formatSize(file.s)}, {t("receivedAt", { time: formatTime(file.at) })}</small>
        </span>
      </a>
      <div className="file-actions">
        {kind && <PrimaryButton onClick={copy} small pulse={pulse}>{t("copy")}</PrimaryButton>}
        <button className="btn-ghost btn-ghost--sm icon" title={t("delete")} onClick={() => onDelete(file.n)}><Icon name="close" size={14} /></button>
      </div>
      {hasPreview(file.n, file.s) && <ImagePreview name={file.n} src={`${fileUrl(file.n)}?at=${file.at}`} />}
    </div>
  );
}
