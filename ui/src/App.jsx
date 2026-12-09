import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import * as api from "./lib/api.js";
import { copyElementText, formatSize, formatTime, loadPref, savePref } from "./lib/browser.js";
import { count, t } from "./lib/i18n.js";
import Surface from "./components/Surface.jsx";
import Button from "./components/Button.jsx";
import Icon from "./components/Icon.jsx";
import Clip from "./components/Clip.jsx";
import Composer from "./components/Composer.jsx";
import FilesPanel from "./components/FilesPanel.jsx";
import BinPage from "./components/BinPage.jsx";
import Row from "./components/Row.jsx";
import { usePresence } from "./components/usePresence.js";
import { duration, flip, pageTransition } from "./lib/motion.js";

const NOTICE_MS = 6000;
const OFFLINE_DELAY_MS = 3000;

const byId = c => c.id;
const byKey = n => n.id;
const same = x => x;
let noticeCount = 0;

// Where a command comes from or goes to when it changes list: the latest card sits above the history.
const latestMotion = {
  enter: (key, before) => (before?.has(key) ? "from-below" : "from-above"),
  leave: (key, before, after) => (after?.has(key) ? "to-below" : "collapse"),
};
const historyMotion = {
  enter: (key, before) => (before === key ? "from-above" : "expand"),
  leave: (key, before, after) => (after === key ? "to-above" : "collapse"),
};

// "2 commandes et 1 fichier", or "" when both are zero.
function describe(clips, files) {
  const parts = [];
  if (clips) parts.push(count(clips, "command"));
  if (files) parts.push(count(files, "file"));
  return parts.length > 1 ? t("and", { a: parts[0], b: parts[1] }) : parts[0] || "";
}

export default function App() {
  // `loads` counts the states received: the first one appears without motion.
  const [state, setState] = useState({ clips: [], files: [], bin: [], loads: 0 });
  const [effects, setEffects] = useState(() => !!window.relaisEffects?.isOn());
  const [swapped, setSwapped] = useState(() => loadPref("relais-swap") === "1");
  const [dragging, setDragging] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const [connection, setConnection] = useState("connecting");
  const [notice, setNoticeState] = useState(null);
  const setNotice = value => setNoticeState(value && { ...value, id: ++noticeCount });
  // The deleted items have their own page (#bin), so the back button returns to the main screen.
  const [page, setPage] = useState(() => (location.hash === "#bin" ? "bin" : "main"));
  // What the main page showed when the bin page opened: on return, whatever is new there
  // (restored meanwhile) unfolds in place instead of being already there.
  const [seen, setSeen] = useState(null);
  const openedHere = useRef(false);
  const address = useRef(null);

  // The page change slides through a view transition, forward into the bin, back out of it.
  useEffect(() => {
    const onHash = () => {
      const next = location.hash === "#bin" ? "bin" : "main";
      pageTransition(() => setPage(next), next === "bin" ? "forward" : "back");
    };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  const openBin = () => {
    openedHere.current = true;
    setSeen({ clips: new Set(state.clips.map(byId)), files: new Set(state.files.map(f => f.n)) });
    location.hash = "bin";
  };
  const closeBin = () => {
    if (openedHere.current) window.history.back();
    else {
      window.history.replaceState(null, "", location.pathname);
      pageTransition(() => setPage("main"), "back");
    }
  };

  // The server pushes the full state on every change, so all viewers stay in sync.
  // "Offline" shows only after OFFLINE_DELAY_MS, so a quick server restart goes unnoticed.
  useEffect(() => {
    let offlineTimer;
    const receive = data => setState(s => ({ ...data, loads: s.loads + 1 }));
    const unsubscribe = api.subscribe(receive, status => {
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

  // Deleted content waits 10 minutes on the "Recently deleted" page, where it is restored or purged.
  // A single deletion shows no notice: the count on the tool bar button is the feedback.
  const removeClip = id => attempt(() => api.deleteClip(id), t("deleteFailed"));
  const removeFile = name => attempt(() => api.deleteFile(name), t("deleteFailed"));
  const restore = (id, text) => attempt(() => api.restore(id, text), t("restoreFailed"));
  const restoreAll = () => attempt(api.restoreAll, t("restoreFailed"));
  const purge = id => attempt(() => api.purge(id), t("deleteFailed"));
  const copyFailed = () => setNotice({ text: t("copyBlocked") });

  // Reversible, so no confirmation: everything goes to the bin and the notice offers it back.
  const clearAll = async () => {
    if (!state.clips.length && !state.files.length) return;
    if (await attempt(api.clearAll, t("clearFailed"))) {
      setNotice({ text: t("cleared"), action: { label: t("restoreAll"), run: restoreAll } });
    }
  };

  const copyAddress = async () => {
    if (await copyElementText(address.current)) setNotice({ text: t("addressCopied") });
  };

  // The two columns trade places by sliding (FLIP: the layout changes at once, a transform
  // takes each column from where it was).
  const toggleSwap = () => {
    const next = !swapped;
    savePref("relais-swap", next ? "1" : "0");
    flip([...document.querySelectorAll(".columns > section")], () => flushSync(() => setSwapped(next)));
  };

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
  const animate = state.loads > 1;

  // The badge of the "Deleted" button bounces once when its count changes (the class lasts one spring).
  const [badge, setBadge] = useState({ count: null, pop: false });
  if (state.loads > 0 && bin.length !== badge.count) setBadge({ count: bin.length, pop: badge.count !== null });
  useEffect(() => {
    if (!badge.pop) return;
    const timer = setTimeout(() => setBadge(b => ({ ...b, pop: false })), duration("--spring-bouncy-duration"));
    return () => clearTimeout(timer);
  }, [badge]);

  const notices = usePresence(notice ? [notice] : [], byKey);
  const offline = usePresence(connection === "offline" ? ["offline"] : [], same);

  return (
    <main className={swapped ? "swapped" : undefined}>
      <header>
        <h1>Relais<span>.</span></h1>
        {page === "main" ? (
          <nav className="glass tools" aria-label={t("actions")}>
            <button className="tool" onClick={toggleSwap} title={t("swapTitle")}>
              <Icon name="swap" size={17} /> <span className="tool-label">{t("swap")}</span>
            </button>
            <button className="tool" aria-pressed={effects} onClick={() => setEffects(window.relaisEffects?.toggle() ?? false)}
              title={t("effectsTitle")}>
              <Icon name="effects" size={17} /> <span className="tool-label">{t("effects")}</span>
            </button>
            <button className="tool danger" onClick={clearAll} title={t("clearAllTitle")}>
              <Icon name="trash" size={17} /> <span className="tool-label">{t("clearAll")}</span>
            </button>
            <button className="tool tool-history" onClick={openBin} title={t("binToolTitle", { what: binSummary || t("binEmpty") })}>
              <Icon name="history" size={17} /> <span className="tool-label">{t("binTool")}</span>
              {bin.length > 0 && <span key={bin.length} className={badge.pop ? "badge pop" : "badge"}>{bin.length}</span>}
            </button>
          </nav>
        ) : <span aria-hidden="true" />}
        <button className="address" data-connection={connection} onClick={copyAddress}
          title={connection === "offline" ? t("offlineTitle") : t("addressTitle")}>
          <span className="address-dot" aria-hidden="true" />
          {offline.map(e => (
            <span key={e.key} className="address-offline" data-phase={e.phase === "present" ? undefined : e.phase}
              aria-hidden={e.phase === "leave" || undefined}>
              <span>{t("offline")}</span>
            </span>
          ))}
          <span ref={address}>{location.host}</span>
        </button>
      </header>

      <div className="page">
        {page === "bin" ? (
          <BinPage entries={bin} animate={animate} onBack={closeBin} onRestore={restore} onRestoreAll={restoreAll} onPurge={purge} />
        ) : (
          <MainPage latest={latest} history={history} files={state.files} animate={animate} seen={seen}
            dragging={dragging} uploadStatus={uploadStatus} dropHandlers={dropHandlers} onSend={send} onUpload={upload}
            onDeleteClip={removeClip} onDeleteFile={removeFile} onCopyFailed={copyFailed}
            onCopyFileFailed={() => setNotice({ text: t("copyFileFailed") })} />
        )}
      </div>

      <div className="toasts" aria-live="polite">
        {notices.map(({ key, item, phase }) => (
          <div key={key} className="glass notice" data-phase={phase === "present" ? undefined : phase}
            role={phase === "leave" ? undefined : "status"} inert={phase === "leave" || undefined} aria-hidden={phase === "leave" || undefined}>
            <span>{item.text}</span>
            {item.action && (
              <Button variant="tinted" small ghost={phase === "leave"} onClick={() => { item.action.run(); setNotice(null); }}>{item.action.label}</Button>
            )}
          </div>
        ))}
      </div>
    </main>
  );
}

// Commands and files. The latest card and the history are two animated lists: a new command enters
// the card from above while the previous one leaves it downwards and unfolds at the top of the history;
// deleting the latest command lifts the next one from the history into the card.
function MainPage({ latest, history, files, animate, seen, dragging, uploadStatus, dropHandlers, onSend, onUpload,
  onDeleteClip, onDeleteFile, onCopyFailed, onCopyFileFailed }) {
  const historyIds = history.map(byId);
  const restored = key => !!seen && !seen.clips.has(key) && "expand";
  const latestRows = usePresence(latest ? [latest] : [], byId, {
    animate, initial: restored, ctx: new Set(historyIds), ctxKey: historyIds.join(" "), ...latestMotion,
  });
  const historyRows = usePresence(history, byId, {
    animate, initial: restored, ctx: latest?.id, ctxKey: latest?.id ?? "", ...historyMotion,
  });

  return (
    <div className="columns">
      <section className="col-commands">
        <Surface>
          <h2 className="section">
            <span>{t("latest")}</span>
            {latest && <time className="timestamp">{formatTime(latest.at)}</time>}
          </h2>
          {latestRows.length > 0 && (
            <div className="rows rows--slot">
              {latestRows.map(e => (
                <Row key={e.key} entry={e}>
                  <Clip clip={e.item} latest ghost={e.phase === "leave"} onDelete={onDeleteClip} onCopyFailed={onCopyFailed} />
                </Row>
              ))}
            </div>
          )}
          {!latest && <small className="empty-note">{t("nothingYet")}</small>}
        </Surface>
        <Surface>
          <Composer onSend={onSend} />
        </Surface>
        <Surface>
          <h2 className="section">{t("history")}</h2>
          {historyRows.length > 0 && (
            <div className="rows">
              {historyRows.map(e => (
                <Row key={e.key} entry={e}>
                  <Clip clip={e.item} ghost={e.phase === "leave"} onDelete={onDeleteClip} onCopyFailed={onCopyFailed} />
                </Row>
              ))}
            </div>
          )}
          {!history.length && <small className="empty-note">{t("empty")}</small>}
        </Surface>
      </section>

      <section className="col-files">
        <div className="files-zone" {...dropHandlers}>
          <Surface>
            <FilesPanel files={files} dragging={dragging} status={uploadStatus} animate={animate}
              isNew={name => !!seen && !seen.files.has(name)}
              onPick={onUpload} onDelete={onDeleteFile} onCopyFailed={onCopyFileFailed} />
          </Surface>
        </div>
      </section>
    </div>
  );
}
