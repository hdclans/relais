import { useState } from "react";
import Button from "./Button.jsx";
import { loadPref, savePref } from "../lib/browser.js";
import { t } from "../lib/i18n.js";

// Text field + "Enter adds a line" switch + Send. onSend resolves to true once the text is shared.
// Switch off: Enter sends, Shift+Enter adds a line. Switch on: Enter adds a line. Ctrl+Enter always sends.
export default function Composer({ onSend }) {
  const [text, setText] = useState("");
  const [newLine, setNewLine] = useState(() => loadPref("relais-enter") === "newline");

  const send = async () => {
    if (!text.trim()) return;
    if (await onSend(text)) setText("");
  };

  const toggleNewLine = () =>
    setNewLine(on => {
      savePref("relais-enter", on ? "send" : "newline");
      return !on;
    });

  const onKeyDown = e => {
    if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
    if (e.ctrlKey || (!newLine && !e.shiftKey)) {
      e.preventDefault();
      send();
    }
  };

  return (
    <>
      <textarea rows={4} value={text} placeholder={t("placeholder")} aria-label={t("composerLabel")}
        onChange={e => setText(e.target.value)} onKeyDown={onKeyDown} />
      <div className="composer-actions">
        <button type="button" role="switch" aria-checked={newLine} className="switch" onClick={toggleNewLine}
          title={t("enterTitle")}>
          <span className="switch-track" aria-hidden="true"><span className="switch-knob" /></span>
          <span className="switch-text">
            <span className="switch-label">{t("newLine")}</span>
            <span className="switch-hint">{newLine ? t("newLineOn") : t("newLineOff")}</span>
          </span>
        </button>
        <span className="spacer" />
        <Button variant="prominent" onClick={send} disabled={!text.trim()}>{t("send")}</Button>
      </div>
    </>
  );
}
