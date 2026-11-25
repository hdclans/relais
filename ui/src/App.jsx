import { useEffect, useRef, useState } from "react";
import * as api from "./lib/api.js";
import { formatSize, formatTime, loadPref, savePref } from "./lib/browser.js";
import { count, t } from "./lib/i18n.js";
import GlassPanel from "./components/GlassPanel.jsx";
import Icon from "./components/Icon.jsx";
import Clip from "./components/Clip.jsx";
import Composer from "./components/Composer.jsx";
import FilesPanel from "./components/FilesPanel.jsx";
import BinPage from "./components/BinPage.jsx";

const NOTICE_MS = 6000;
const OFFLINE_DELAY_MS = 3000;

// "2 commandes et 1 fichier", or "" when both are zero.
function describe(clips, files) {
  const parts = [];
  if (clips) parts.push(count(clips, "command"));
  if (files) parts.push(count(files, "file"));
  return parts.length > 1 ? t("and", { a: parts[0], b: parts[1] }) : parts[0] || "";
}

export default function App() {
  const [state, setState] = useState({ clips: [], files: [], bin: [] });
  const [effects, setEffects] = useState(() => !!window.relaisEffects?.isOn());
  const [swapped, setSwapped] = useState(() => loadPref("relais-swap") === "1");
  const [dragging, setDragging] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const [connection, setConnection] = useState("connecting");
  const [notice, setNotice] = useState(null);
  // The deleted items have their own page (#bin), so the back button returns to the main screen.
  const [page, setPage] = useState(() => (location.hash === "#bin" ? "bin" : "main"));
  const openedHere = useRef(false);

  useEffect(() => {
    const onHash = () => setPage(location.hash === "#bin" ? "bin" : "main");
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  const openBin = () => {
    openedHere.current = true;
    location.hash = "bin";
  };
  const closeBin = () => {
    if (openedHere.current) window.history.back();
    else {
      window.history.replaceState(null, "", location.pathname);
      setPage("main");
    }
  };

  // The server pushes the full state on every change, so all viewers stay in sync.
  // "Offline" shows only after OFFLINE_DELAY_MS, so a quick server restart goes unnoticed.
  useEffect(() => {
    let offlineTimer;
    const unsubscribe = api.subscribe(setState, status => {
      if (status === "offline") {
        offlineTimer ??= setTimeout(() => setConnection("offline"), OFFLINE_DELAY_MS);
        return;
      }
      clearTimeout(offlineTimer);
      offlineTimer = undefined;
      setConnection(status);
      if (status === "closed") setTimeout(() => location.reload(), 3000);
    });
    return () => { clearTimeout(offlineTimer); unsubscribe(); };
  }, []);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), NOTICE_MS);
    return () => clearTimeout(timer);
  }, [notice]);

  // Run an API call; on failure show why and resolve to false.
  const attempt = async (action, failure) => {
    try {
      await action();
      return true;
    } catch (err) {
      setNotice({ text: t("failure", { what: failure, why: err.message }) });
      return false;
    }
  };

  const send = text => attempt(() => api.sendClip(text), t("sendFailed"));

  const upload = async list => {
    const files = [...list];
    // Checked here too: the server refuses large bodies without reading them. The free space
    // is counted down along the batch, since the state may not have caught up between files.
    let { upload: max, free } = state.limits ?? {};
    try {
      for (const [i, file] of files.entries()) {
        if (max != null && file.size > max) throw new Error(t("tooBig", { name: file.name, max: formatSize(max) }));
        if (free != null && file.size > free) throw new Error(t("storageFull"));
        setUploadStatus(t("uploading", { n: i + 1, total: files.length, name: file.name }));
        await api.uploadFile(file);
        if (free != null) free -= file.size;
      }
      setUploadStatus("");
    } catch (err) {
      setUploadStatus(t("uploadFailed", { why: err.message }));
    }
  };

  // Deleted content waits 10 minutes in the bin card, where it is restored or purged.
  const removeClip = id => attempt(() => api.deleteClip(id), t("deleteFailed"));
  const removeFile = name => attempt(() => api.deleteFile(name), t("deleteFailed"));
  const restore = (id, text) => attempt(() => api.restore(id, text), t("restoreFailed"));
  const restoreAll = () => attempt(api.restoreAll, t("restoreFailed"));
  const purge = id => attempt(() => api.purge(id), t("deleteFailed"));
  const copyFailed = () =>
    setNotice({ text: t("copyBlocked") });

  const clearAll = async () => {
    const what = describe(state.clips.length, state.files.length);
    if (!what) return;
    if (confirm(t("clearConfirm", { what }))) await attempt(api.clearAll, t("clearFailed"));
  };

  const toggleSwap = () =>
    setSwapped(on => {
      savePref("relais-swap", on ? "0" : "1");
      return !on;
    });

  // Ctrl+V with the pointer over the files column shares the clipboard files
  // (screenshots, files copied in the file manager). Text pasted into a field stays text.
  const overFiles = useRef(false);
  const uploadRef = useRef(upload);
  useEffect(() => { uploadRef.current = upload; });
  useEffect(() => {
    const onPaste = e => {
      const data = e.clipboardData;
      if (!overFiles.current || !data?.files.length) return;
      if (e.target.closest?.("textarea, input") && data.types.includes("text/plain")) return;
      e.preventDefault();
      uploadRef.current(data.files);
    };
    document.addEventListener("paste", onPaste);
    return () => document.removeEventListener("paste", onPaste);
  }, []);

  const dropHandlers = {
    onPointerEnter: () => { overFiles.current = true; },
    onPointerLeave: () => { overFiles.current = false; },
    onDragOver: e => { e.preventDefault(); setDragging(true); },
    onDragLeave: e => { if (!e.currentTarget.contains(e.relatedTarget)) setDragging(false); },
    onDrop: e => {
      e.preventDefault();
      setDragging(false);
      if (e.dataTransfer.files.length) upload(e.dataTransfer.files);
    },
  };

  const [latest, ...history] = state.clips;
  const bin = state.bin ?? [];
  const binSummary = describe(bin.filter(e => e.k === "clip").length, bin.filter(e => e.k === "file").length);

  return (
    <main className={swapped ? "swapped" : undefined}>
      <header>
        <h1>Relais<span>.</span></h1>
        {page === "main" && <nav className="tools" aria-label={t("actions")}>
          <button className="tool" onClick={toggleSwap} title={t("swapTitle")}>
            <Icon name="swap" size={16} /> <span className="tool-label">{t("swap")}</span>
          </button>
          <button className="tool" aria-pressed={effects} onClick={() => setEffects(window.relaisEffects?.toggle() ?? false)}
            title={t("effectsTitle")}>
            <Icon name="effects" size={16} /> <span className="tool-label">{t("effects")}</span>
          </button>
          <button className="tool danger" onClick={clearAll} title={t("clearAllTitle")}>
            <Icon name="trash" size={16} /> <span className="tool-label">{t("clearAll")}</span>
          </button>
          <button className="tool tool-history" onClick={openBin} title={`${t("binTitle")} · ${t("binWindow")} · ${binSummary || t("binEmpty")}`}>
            <Icon name="history" size={16} /> <span className="tool-label">{t("binTitle")}</span>
            {bin.length > 0 && <span className="badge">{bin.length}</span>}
          </button>
        </nav>}
        {page === "bin" && <span aria-hidden="true" />}
        <span className="address" data-connection={connection}
          title={connection === "offline" ? t("offlineTitle") : t("addressTitle")}>
          {connection === "offline" && t("offline")}{location.host}
        </span>
      </header>

      {page === "bin" ? (
        <BinPage entries={bin} onBack={closeBin} onRestore={restore} onRestoreAll={restoreAll} onPurge={purge} />
      ) : (
      <div className="columns">
        <section className="col-commands">
          <GlassPanel>
            <h2 className="section">{t("latest")}{latest && <span className="timestamp"> · {formatTime(latest.at)}</span>}</h2>
            {latest ? <Clip key={latest.id} clip={latest} latest onDelete={removeClip} onCopyFailed={copyFailed} /> : <small>{t("nothingYet")}</small>}
          </GlassPanel>
          <GlassPanel>
            <Composer onSend={send} />
          </GlassPanel>
          <GlassPanel>
            <h2 className="section">{t("history")}</h2>
            {history.length ? history.map(c => <Clip key={c.id} clip={c} onDelete={removeClip} onCopyFailed={copyFailed} />) : <small>{t("empty")}</small>}
          </GlassPanel>
        </section>

        <section className="col-files">
          <div className="files-zone" {...dropHandlers}>
            <GlassPanel>
              <FilesPanel files={state.files} dragging={dragging} status={uploadStatus} onPick={upload} onDelete={removeFile}
                onCopyFailed={() => setNotice({ text: t("copyFileFailed") })} />
            </GlassPanel>
          </div>
        </section>
      </div>
      )}

      <div className="toasts">
        {notice && (
          <div className="notice" role="status">
            <span>{notice.text}</span>
          </div>
        )}
      </div>
    </main>
  );
}
