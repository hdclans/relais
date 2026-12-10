# Changelog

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
