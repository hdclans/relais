# Relais — notes for coding agents

Relais shares commands and small files across a LAN through one web page; the server pushes every change to all open pages over Server-Sent Events.
The README covers usage and install; this file covers what the code does not say.

## Layout

- `relais/` — the server package, stdlib only: `config` (RELAIS_* settings), `i18n`, `storage`, `shield`, `check` (browser check), `handler` (routes, HTTP API in its docstring), `server`, `__main__` (`python3 -m relais`).
- `locales/` — `fr.json` and `en.json`, each with a `server` and a `ui` part; the interface bundle imports them whole, so a new server text needs a rebuild of `app.js` too.
- `web/` — what the server serves. `web/static/app.js` is a **build artifact** of `ui/`, committed so the server runs without Node.
- `ui/` — React source. After any change in `ui/src`, run `npm ci && npm run build` in `ui/` and commit the rebuilt `app.js` with it.
- `deploy/relais.service` — systemd unit (install path `/opt/relais`, data in `/var/lib/relais`).
- `Dockerfile`, `compose.yaml` — container image (non-root, data in the `/data` volume, port 789); the `docker` CI job builds and checks it. A new top-level folder the server needs must also be copied in the Dockerfile and allowed in `.dockerignore`.
- `tests/` — stdlib `unittest` suite that runs a real server on a free port.
- `ui/e2e/` — Playwright browser tests (two servers, fr and en, started by `ui/playwright.config.js`), with axe accessibility checks. Measure `.lbtn`, not `.lbtn-face`: the face drifts towards the pointer. `motion.spec.js` checks the animations and that Reduce Motion stops them.

## Conventions

- Server stays dependency-free and Python 3.9 compatible: it is the `python3` of RHEL 9 and its derivatives, supported by Red Hat until 2032.
- Access stays friction-free: no accounts, no keys, no approval step. A browser passes a one-time automatic check (proof of work in `web/static/verify.js`, `relais_pass` cookie for 30 days, renewed while used); network allowlist, origin and host checks do the rest. Scripts may use the optional `RELAIS_TOKEN` (`Authorization: Bearer`), checked in `Handler.gate` in place of the pass; the page never asks for it. New endpoints go through `Handler.gate`, and state-changing ones are POST so `same_origin` covers them.
- `verify.js` carries its own SHA-256: `crypto.subtle` does not exist on plain `http://`. `POW_BITS` (`relais/check.py`) must stay around 16 so the check takes about a second.
- Every state change calls `notify()` so open pages update; actions log one line with the client IP.
- The shield (`relais/shield.py`) rates every request per client address and blocks an address after refused requests pile up. Limits sit far above human use: a refusal is a 403/404/400/405/414/501 (a 429 counts a tenth, since the UI waits it out). Reply through `fail()` so refusals are counted; new POST routes get a bucket in `do_POST`. Loopback is exempt (`Shield.exempt`); `tests/test_shield.py` reruns the content, undo and access suites with it shielded, so normal use is proven not to trip it.
- Nothing is deleted at once: `/del` and `/clear` move commands (`data/deleted.json`) and files (`data/deleted/`, capped at the storage quota) to the bin for `UNDO_WINDOW`. The UI shows it on its own page (`#bin`, opened from the "Historique" button of the tool bar; `state.bin`): `/undo?deleted=<id>` restores one entry (a body replaces an edited command's text and brings it back on top), `/undo` restores all, `/purge?deleted=<id>` deletes for good. Deletions show no toast: the History button's count is the feedback.
- User-facing texts exist in French and English (`RELAIS_LANG`, chosen at install, no switch in the page): all texts in `locales/<lang>.json`. Add every new text to both languages; tests fail when keys or `{placeholders}` differ. Code, comments and commit messages are English.
- The README exists in English (`README.md`) and French (`README.fr.md`), each with screenshots and demo of its language (`docs/*.png|gif` and `docs/*.en.png|gif`): change both together. Security details live in `SECURITY.md`, development steps in `CONTRIBUTING.md`.
- Shared state hangs off the server (`server.config`, `store`, `check`, `shield`, `texts`), never module globals; importing a module has no side effect. Tunable limits are attributes, so tests change them per server.
- HTTPS is optional (`Server.tls`); the handshake runs in `Handler.handshake`, never in the accept loop.
- Colors come from the CSS variables in `web/static/style.css`; every hover and focus state uses the accent palette. Text stays at 4.5:1 or more (white on a pink button hover uses `--accent-button-hover`). Every Copy button is filled pink like the main one; the other row actions (delete, fold) are small ghost buttons. The tool bar buttons all look alike (icon and name, grey on hover); a switched-on tool (Effects) only turns its icon pink.
- Actions laid over a text box (`.clip-actions`) get their ref from `useActionsWidth()`: it stores their width in `--actions`, which the box uses as right padding. Never hard-code that padding.
- Animate `transform` and `opacity` only, so motion stays on the compositor. Heights fold through `grid-template-rows` (0fr / 1fr) or `interpolate-size`, never measured per frame, except the edit/cancel switch of a bin entry (`heightMorph`). Durations and curves are the `--spring-*` / `--duration-*` tokens at the top of `style.css`, read by `ui/src/lib/motion.js` for the JavaScript side, so Reduce Motion (1 ms tokens) reaches everything.

## Gotchas

- **liquid-glass-react** is built for a single floating, centered element. `.panel` rules in `style.css` pin its layers to an in-flow card and disable its SVG distortion: behind the animated background that filter re-renders every frame and stutters the whole page. Keep those overrides when touching panels.
- **Primary buttons** (`LiquidButton`) are plain CSS on purpose: the library's filter leaves dark artifacts on small buttons. Their motion is written to `style.transform` outside React.
- **Animated lists** (`usePresence.js` + `Row.jsx`): the list itself changes at once; a removed row stays drawn for a moment as an inert, `aria-hidden` picture (`ghost`) that drops the test classes (`clip`, `clip--latest`, `bin-entry`...), so selectors never match it. A row that enters never fades (its text keeps full contrast for axe). Rows only animate after the first load (`animate`), so opening the page draws everything at once.
- **Swap** slides the columns (FLIP in `motion.js`); **page change** to and from History is a View Transition (`pageTransition`) with no root snapshot, so the Vanta canvas keeps running under it. Both are skipped under Reduce Motion and where the API is missing.
- **Folded commands** (`Clip.jsx`) clip an inner span, not the `<pre>`, so no second line shows through its padding; Copy still reads the whole `<pre>`, newlines and tabs included.
- **`history` in `App.jsx`** is the list of older commands: use `window.history` for the browser history.
- **Copying files** (`copyKind`, `copyFile` in `ui/src/lib/browser.js`): browsers only hold text and images in the clipboard, images only over https. Text files are decoded by BOM, then UTF-8, then windows-1252; on plain http they go through a hidden textarea and execCommand.
- **Copy** falls back to `document.execCommand("copy")`: on plain `http://` LAN addresses `navigator.clipboard` is unavailable.
- **429 and the UI**: `post()` in `ui/src/lib/api.js` waits out `Retry-After` and retries, so a large batch of uploads slows down instead of failing.
- **Uploads** stream into `data/incoming/` and are moved into `data/files/` when complete; never read a whole file into memory. Whatever fails before the move, `receive_file` removes the temporary file and its reservation.
- **File names** go through `safe_name` (no folder, no control character, 200 bytes at most) before any file system call; bin files are named and read by `bin_file_name` / `split_bin_file_name` only.
- **The shared state** (`Store.state_json`) is built once per `(version, reserved)` and reused by every page: a change that skips `notify()` stays invisible. Tests that edit the store directly call `notify()`.
- **Connections** get `HEADER_TIMEOUT` (10 s) for the request line and headers, then `SOCKET_TIMEOUT` (60 s). The server speaks HTTP/1.0 on purpose: one request per connection, so no idle keep-alive holds a slot.
- **A stream beyond the limit** gets the state as an `event: once` and is closed; the page reconnects later without showing "Hors ligne".
- **Content-Security-Policy** on the page forbids inline scripts: keep scripts in files under `web/static/`.
- **Effects** (Vanta background + glass distortion) start off on software WebGL renderers; `web/static/background.js` owns that switch and exposes `window.relaisEffects`.
- `web/static/vendor/vanta.rings.min.js` is patched (ring palette). Re-apply the palette after upgrading Vanta.
- Default port 789 is privileged on Linux: use `RELAIS_PORT=8080` for local runs.

## Done means

`python3 -m unittest discover -s tests` passes, `ruff check .` is clean and coverage stays at 90 % or more, `npm run lint` and `npm run e2e` pass in `ui/` (see CONTRIBUTING.md), a fresh browser reaches the app through the check in a few seconds without any click, and in two browser tabs: a command sent in one appears in the other at once, Copy works, a file uploads and downloads, deleted commands and files show on the "Historique" page, where restore, edit-and-restore, delete for good and "Tout restaurer" after "Tout vider" work, stopping the server shows "Hors ligne" after 3 s, the layout holds at 420 px wide; with `RELAIS_LANG=en` every text on the page and the check is English.
