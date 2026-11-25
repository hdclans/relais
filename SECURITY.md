# Security

## Supported versions

Only the latest release receives security fixes. Install and update by release tag (see the README).

## Reporting a vulnerability

Please do not open a public issue. Report it privately to the repository owner on GitHub, with the version, the steps to reproduce and the impact you expect. Reports get an answer within a few working days, and a fixed release once confirmed.

## Threat model

Relais is built for a **trusted internal network**: a team shares commands and files between workstations, with no accounts.

**Assets:** the shared commands and files, the availability of the service, and the server it runs on.

**Trusted by design:** anyone who reaches Relais from an allowed network with a browser. They can read, add and delete everything that is shared. There are no per-user rights, and that is intended: access must take one click from any new workstation.

**Not trusted, and what stops them:**

| Threat | Protection |
|---|---|
| Devices outside the allowed networks (guest Wi-Fi, Internet) | `RELAIS_ALLOW`: private ranges by default, best set to the subnets actually used. Anything else gets 403 before any other processing. |
| Scanners, worms and bots that do not target Relais | One-time browser check: a proof of work of about one second, then a signed pass cookie (`HttpOnly`, `SameSite=Lax`, 30 days, renewed while used). Every route except the page, its static files and the check itself needs the pass. It slows down untargeted traffic; it is not an authentication (see [Known limitations](#known-limitations)). |
| Scripts holding a wrong token | `RELAIS_TOKEN` (optional, 16 characters or more) is compared in constant time; a wrong one is refused like any other request and counts towards a block, so it cannot be guessed. A request that carries an `Authorization` header never falls back to the browser pass. |
| Malicious websites open in a user's browser (CSRF, DNS rebinding, clickjacking) | Origin check on every POST, host-name allowlist, Content-Security-Policy without inline scripts, `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `nosniff`, `no-referrer`. |
| Floods, scanners and brute force | Shield, see below. |
| Path traversal | Uploaded names are reduced to a base name; downloads come from the files folder only; static paths are resolved and checked against their folder. |
| Malicious files | Served as `application/octet-stream` attachments with `nosniff`: never rendered or executed by Relais. |
| Disk and memory exhaustion | Per-file and total quotas, reserved when an upload starts and released on any failure; file names stripped of control characters and capped at 200 bytes; uploads and downloads streamed in 256 KB chunks; content expires after 7 days; connection limits. |
| Accidental or malicious deletion | Everything deleted, one by one or with "Clear all", waits 10 minutes in the "Historique" ("History") page: it can be restored, or deleted for good. |
| Eavesdropping on the network | Optional HTTPS (TLS 1.2 or later); the pass cookie is then marked `Secure`. |
| Compromise of the service | Python standard library only, no shell or code evaluation. The provided systemd unit runs it as a throwaway user (`DynamicUser`) with only `CAP_NET_BIND_SERVICE`, a read-only system (`ProtectSystem=strict`), private data (`UMask=0077`), no devices, no kernel or clock access, network sockets only and a system call filter: `systemd-analyze security relais` rates it 1.4 (OK). |

## Shield

Limits apply per client address and sit far above human use. Beyond a rate limit the server answers 429 with `Retry-After`, and the interface waits and retries on its own.

| Limit | Value |
|---|---|
| Requests | 300 at once, then 10 per second |
| Commands, deletions, clear, restore, delete for good | 60 at once, then 1 per second |
| Uploads | 300 at once, then 5 per second |
| Browser checks | 10 at once, then 1 every 6 seconds |
| Live pages | 10 (beyond: the page refreshes every 10 seconds) |
| Connections | 40 |
| Whole server | 500 connections and 150 live pages; a connection that sends no request within 10 seconds is closed |
| Block | 30 refused requests within a minute (403, 404, 400, 405, 414, 501; a 429 counts a tenth) block the address for 15 minutes |
| Browser check difficulty | About 1 second, up to about 4 seconds while many checks are requested |

Loopback addresses are exempt.

## Known limitations

These are accepted trade-offs for an internal tool:

- **No authentication.** Everyone on an allowed network shares one space. Relais is not meant for passwords or secrets.
- **The token is shared.** Whoever holds `RELAIS_TOKEN` has the access of the page, from allowed networks. Over plain HTTP it can be read on the network: with a token, prefer HTTPS.
- **Clear-text HTTP by default.** On a network that is not fully trusted, turn on HTTPS with a certificate the workstations trust.
- **The browser check** stops scanners and simple bots, not a person with a browser on an allowed network, nor a script written for Relais: such a script solves it in a fraction of a second and gets a 30-day pass. The shield and the 10-minute bin limit what either can do. Command-line tools (`curl`, PowerShell) have access only through `RELAIS_TOKEN`, when it is set.
- **Limits are per IP address.** Clients behind one NAT share them. Addresses cannot be spoofed over TCP, but an IPv6 workstation can hold many addresses: allow only the IPv6 prefixes you need, or none.
- **`private` is broad.** It includes `100.64.0.0/10`, used by VPNs such as Tailscale and by carrier-grade NAT. On a server that sees operator addresses, list the real subnets in `RELAIS_ALLOW`.
- **Disk use** can reach about twice `RELAIS_MAX_STORAGE` for up to 10 minutes: shared files and the bin are each capped at the quota. Restoring never brings shared files above the quota.
- **Delete for good** removes an entry from Relais at once; the disk blocks are not overwritten.
- **Logs** hold one line per action with the client address, file names and sizes, never contents (`journalctl -u relais`).

## HTTPS

Use a certificate the workstations trust, for example one issued by the internal certificate authority, placed in `/etc/relais/`. Add with `sudo systemctl edit relais`, then `sudo systemctl restart relais`:

```ini
[Service]
LoadCredential=tls.crt:/etc/relais/relais.crt
LoadCredential=tls.key:/etc/relais/relais.key
Environment=RELAIS_TLS_CERT=%d/tls.crt RELAIS_TLS_KEY=%d/tls.key
```

The address becomes `https://<server-name>:789`. A self-signed certificate raises a warning on every workstation: keep it for tests.

## Deployment advice

1. **Server placement:** put the server on an internal VLAN, such as the IT or staff VLAN. Never in a DMZ, never behind a port forward from the Internet.
2. **Allowed networks:** set `RELAIS_ALLOW` to the VLANs that need Relais, for example wired staff, staff Wi-Fi and VPN: `RELAIS_ALLOW=127.0.0.0/8,10.0.10.0/24,10.0.20.0/24,10.8.0.0/24`. Leave out guest Wi-Fi, IoT devices, printers and cameras.
3. **Firewall:** allow the Relais port only from those same VLANs, both on the inter-VLAN firewall and with `ufw` on the server (one `ufw allow from <subnet> to any port 789 proto tcp` per VLAN). Each one covers a mistake in the other.
4. **Stable address:** a fixed IP or a DHCP reservation, and an internal DNS name such as `relais.example.lan`, added to `RELAIS_HOSTS`. Workstations then get an address that is easy to remember.
5. **HTTPS:** recommended as soon as workstations connect over Wi-Fi, with a certificate from the internal certificate authority for that DNS name (see [HTTPS](#https)).
6. **Service:** run Relais with the provided unit `deploy/relais.service`: unprivileged, read-only system, private data.
7. **Updates:** install a release tag and update tag by tag.
8. **No reverse proxy on the same machine:** every client would then come from `127.0.0.1`, which the network allowlist accepts and the shield exempts. A proxy that rewrites `Host` also makes every action fail the origin check. Relais serves HTTPS itself: a proxy is not needed.
9. **Backup:** everything lives in the data directory (`/var/lib/relais`): `clips.json` and `deleted.json` are replaced atomically, so a copy at any time is consistent. `secret` only keeps browser passes valid: without it, each browser passes the one-second check again.
