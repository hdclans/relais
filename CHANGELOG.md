# Changelog

## 1.2.0-beta.1

A beta, to try before 1.2.0. On Windows, download `teampaste.exe` and start it; elsewhere, `python3 teampaste.pyz`. The program is not signed: Windows may ask to confirm.

French, English, or both. The project has a new name: see the first point before updating from 1.1.0.

**Name**

- A new logo, two sheets, one just dropped in front of the other (`docs/brand/`).
- Relais becomes TeamPaste, everywhere. To update from 1.1.0, first rename what carries the former name: the `RELAIS_` settings become `TEAMPASTE_`, sign-in included (**a former `RELAIS_AUTH` is ignored, which leaves the server open**), the service becomes `teampaste.service`, its data moves from `/var/lib/relais` to `/var/lib/teampaste` and the Docker volume from `relais-data` to `teampaste-data`.
- Each browser passes the one-second check again, and people sign in again once.

**Language**

- `TEAMPASTE_LANG=auto`, the new default: each page follows the language of its browser, French when it asks for neither French nor English, with a switch in the top right corner and on the sign-in page. The choice is remembered in the browser.
- `TEAMPASTE_LANG=fr` or `en` keeps one language for everyone, without the switch.

**Pictures**

- Ctrl+V shares a screenshot from anywhere on the page, the text field included, under a name with its date and time.
- Shared pictures (PNG, JPEG, GIF, WebP and BMP, up to 20 MB) show in the files list and open at full size. The browser's own menu copies them, over plain HTTP too.
- Over HTTPS, the Copy button of pictures goes up to 20 MB instead of 1 MB, enough for a full-screen capture.

**Installation**

- `teampaste.pyz`: TeamPaste in one file of 1.2 MB, for any computer with Python 3.9 or later. `python3 teampaste.pyz` starts it and prints the address to open; its data stays in `teampaste-data` next to it. Without root, it uses port 8789 when 789 is refused.
- `teampaste.exe`: the same for Windows, without Python. The server now runs on Windows.
- A ready container image, `ghcr.io/hdclans/teampaste`, for x86-64 and ARM.
- Each of them comes with a signed proof that this repository built it (`gh attestation verify teampaste.exe --repo hdclans/teampaste`), and the files with their checksums.

**Interface**

- The page of deleted items is now the trash ("Corbeille"): "Historique" ("History") only names the previous commands.
- Plainer interface: section titles in sentence case, no gradient on the switch, no button drifting towards the pointer.
- File rows say when a file was received or deleted, in full on phones too. The trash says what it holds.

**Security**

- Static files are looked up in a list made at start: an address never becomes a path on the disk.

**Licences and personal data**

- The full licence texts of three.js, Vanta.js and React come with every form of TeamPaste, the container image included.
- `SECURITY.md` lists the personal data kept, where and for how long.

## 1.1.0

Sign-in on request. An install that sets none of the new variables behaves as before: no account, nothing to change when updating.

**Sign-in**

- `RELAIS_AUTH` picks who gets in: `none` (default), `password` (one shared password) or `oidc` (company accounts through Microsoft Entra ID, Google, Keycloak or any OpenID Connect provider).
- With `oidc`, access narrowed by address, domain, group or application role (`RELAIS_OIDC_ALLOW`, `RELAIS_OIDC_GROUPS`), and the account written in the log next to the address.
- Sign-in page in French and English, with the logo of the provider on its button, and a sign-out icon in the top right corner.
- `RELAIS_TOKEN` works in every mode.

**Interface**

- Quieter buttons everywhere: neutral hover on secondary buttons, no pink outline on hover, click or copy. Keyboard focus stays visible, in white.

**Security**

- Signing in needs HTTPS: with `password` or `oidc`, Relais refuses to start over HTTP on the network. With a token over HTTP, it warns at start.
- Sessions end at a time fixed at sign-in (`RELAIS_SESSION`: 30 days with a password, 12 hours with `oidc`); the server keeps only their SHA-256 digests. Changing the password, the provider or who is allowed signs everyone out.
- Sign-ins limited per address: 10 at once, then 1 every 20 seconds.
- Password and client secret read from files (`RELAIS_PASSWORD_FILE`, `RELAIS_OIDC_CLIENT_SECRET_FILE`), for systemd credentials and Compose secrets.
- A setting that would leave the server more open than intended stops the start.
- Stricter page policy (no inline style, no embedding by other sites), and no version in the `Server` header.
- CodeQL and OWASP ZAP look for flaws on every pull request and every week.

**Quality**

- Request handling split into layers, each with one role: connection, access, sign-in, shared space.
- Still the Python standard library only. The CI also starts the container with a password and holds the sign-in modules at 95 % coverage or more.

## 1.0.0

First public release.

**Sharing**

- Commands and files shared instantly with every open page on the local network (Server-Sent Events), with a one-click Copy that keeps every newline and tab.
- Files dropped by drag and drop, picked, or pasted with Ctrl+V over the files column; text files (and images over HTTPS) can be copied instead of downloaded.
- Long commands folded to one line until opened; older commands show their time inside the row.
- Nothing is deleted at once: deleted commands and files, one by one or with "Clear all", wait 10 minutes on the History page, where they can be restored, edited then restored, or deleted for good.
- Content expires after a configurable time; per-file and total quotas are reserved when an upload starts.

**Interface**

- French or English, chosen at install (`RELAIS_LANG`).
- Two swappable columns, a layout that holds from 320 px wide, finger-sized targets on phones.
- Black background, animated background and glass panels, switched off on machines without a GPU.
- Short, smooth motion instead of jumps: rows fold away when deleted and unfold when added or restored, the columns slide when swapped, the History page slides in and out, long commands open and close smoothly; Reduce Motion turns it all off.
- Contrast at 4.5:1 or more, every Copy button filled, checked with axe (WCAG 2.2 A/AA).

**Security**

- No account: access from allowed networks only (`RELAIS_ALLOW`), host-name allowlist, origin check on every change, strict Content-Security-Policy.
- One-time automatic browser check (a proof of work of about a second) with a signed pass renewed while used.
- Optional token for scripts and command-line tools (`RELAIS_TOKEN`, sent as `Authorization: Bearer`).
- Per-address shield: rate limits far above human use, a 15-minute block after repeated refusals, caps on connections and live pages.
- Optional HTTPS (TLS 1.2 or later).
- Docker image and Compose file: unprivileged user, read-only system, no capabilities, health check.
- Hardened systemd unit: throwaway user, read-only system, no devices or kernel access, system call filter (`systemd-analyze security`: 1.4).

**Quality**

- Python standard library only on the server; 128 unit tests with 97 % coverage, 21 browser tests, ruff and ESLint, all in the CI.
