# Security

## Supported versions

Security fixes go to `main`, which the README installs, and to the latest release.

## Reporting a vulnerability

Please do not open a public issue. Report it privately with ["Report a vulnerability"](https://github.com/hdclans/teampaste/security/advisories/new), with the version, the steps to reproduce and the impact you expect. Reports get an answer within a few working days, and a fixed release once confirmed.

## Threat model

TeamPaste is built for a **trusted internal network**: a team shares commands and files between workstations. It is open by default; `TEAMPASTE_AUTH` can ask for a shared password or for company accounts (see the [sign-in guide](docs/sign-in.md)).

**Assets:** the shared commands and files, the availability of the service, and the server it runs on.

**Trusted by design:** whoever gets in. They can read, add and delete everything that is shared: there is one space and no per-user rights, whatever the mode.

| `TEAMPASTE_AUTH` | Who gets in |
|---|---|
| `none` (default) | anyone who reaches TeamPaste from an allowed network with a browser |
| `password` | the same, if they also know the shared password |
| `oidc` | the same, if they also sign in at the provider with an account it accepts and `TEAMPASTE_OIDC_ALLOW` / `TEAMPASTE_OIDC_GROUPS` let in |

`TEAMPASTE_TOKEN`, when it is set, opens every mode from an allowed network.

**Not trusted, and what stops them:**

| Threat | Protection |
|---|---|
| Devices outside the allowed networks (guest Wi-Fi, Internet) | `TEAMPASTE_ALLOW`: private ranges by default, best set to the subnets actually used. Anything else gets 403 before any other processing. |
| Scanners, worms and bots that do not target TeamPaste | One-time browser check: a proof of work of about one second, then a signed pass cookie (`HttpOnly`, `SameSite=Lax`, 30 days, renewed while used). Every route except the page, its static files and the check itself needs the pass. It slows down untargeted traffic; it is not an authentication (see [Known limitations](#known-limitations)). |
| People on an allowed network who should not see the content | `TEAMPASTE_AUTH`. The page, the content and every action then need a session, checked after the network, the host name and the browser check. A setting that would leave the server more open than intended stops the start: short password, shared Entra ID tenant (`common`...), Google without `TEAMPASTE_OIDC_ALLOW`, variable of another mode, misspelt `TEAMPASTE_OIDC_*` name. |
| Password guessing | 10 characters at least, compared in constant time; 10 tries at once then 1 every 20 seconds per address, and a wrong one counts towards a block. |
| Stolen or forged sessions | Random cookie, `HttpOnly`, `SameSite=Lax`, `Secure` over HTTPS. The server keeps only its SHA-256 digest (`sessions.json`, readable by the service only), so a copy of that file opens nothing. The end is fixed at sign-in; signing out ends the session on the server; changing the password, the provider or who is allowed ends them all, and so does a start with `TEAMPASTE_AUTH=none`. |
| Forged or replayed sign-ins (`oidc`) | Authorization code flow with PKCE and a client secret; `state` tied to the browser that started, `nonce`, one use, 10 minutes. The issuer, audience and dates of the ID token are checked. Provider addresses must be HTTPS, and redirects are not followed. |
| Made-up addresses (`oidc`) | An address opens access only if the provider marks it as verified. With Google it must also be a `gmail.com` one or belong to a Google Workspace organisation (`hd` claim), so a personal account opened with a company address does not get in. With Entra ID it is the sign-in name. |
| Scripts holding a wrong token | `TEAMPASTE_TOKEN` (optional, 16 characters or more) is compared in constant time; a wrong one is refused like any other request and counts towards a block, so it cannot be guessed. A request that carries an `Authorization` header never falls back to the browser pass. |
| Malicious websites open in a user's browser (CSRF, DNS rebinding, clickjacking) | Origin check on every POST, host-name allowlist, Content-Security-Policy without inline scripts or styles, `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `Cross-Origin-Resource-Policy`, `nosniff`, `no-referrer`. |
| Floods, scanners and brute force | Shield, see below. |
| Path traversal | Uploaded names are reduced to a base name; downloads come from the files folder only; static files are looked up in a list made at start. |
| Malicious files | Always served as attachments, with `nosniff`, and as `application/octet-stream` except PNG, JPEG, GIF, WebP and BMP pictures, which the page previews and which cannot run anything (SVG can, so it is not previewed). |
| Disk and memory exhaustion | Per-file and total quotas, reserved when an upload starts and released on any failure; file names stripped of control characters and capped at 200 bytes; uploads and downloads streamed in 256 KB chunks; content expires after 7 days; connection limits. |
| Accidental or malicious deletion | Everything deleted, one by one or with "Clear all", waits 10 minutes in the trash ("Corbeille"): it can be restored, or deleted for good. |
| Eavesdropping on the network | HTTPS (TLS 1.2 or later), required as soon as people sign in: with `TEAMPASTE_AUTH`, TeamPaste refuses to start over HTTP on the network. Optional otherwise. Cookies are then marked `Secure`. |
| Compromise of the service | Python standard library only, no shell or code evaluation. The provided systemd unit runs it as a throwaway user (`DynamicUser`) with only `CAP_NET_BIND_SERVICE`, a read-only system (`ProtectSystem=strict`), private data (`UMask=0077`), no devices, no kernel or clock access, network sockets only and a system call filter: `systemd-analyze security teampaste` rates it 1.4 (OK). |

## Shield

Limits apply per client address and sit far above human use. Beyond a rate limit the server answers 429 with `Retry-After`, and the interface waits and retries on its own.

| Limit | Value |
|---|---|
| Requests | 300 at once, then 10 per second |
| Commands, deletions, clear, restore, delete for good | 60 at once, then 1 per second |
| Uploads | 300 at once, then 5 per second |
| Browser checks | 10 at once, then 1 every 6 seconds |
| Sign-ins: passwords tried, trips to the provider and back | 10 at once, then 1 every 20 seconds |
| Live pages | 10 (beyond: the page refreshes every 10 seconds) |
| Connections | 40 |
| Whole server | 500 connections and 150 live pages; a connection that stays silent for 10 seconds before its request is complete is closed |
| Block | 30 refused requests within a minute (403, 404, 400, 405, 414, 501; a 429 counts a tenth, a 401 for a missing session does not count) block the address for 15 minutes |
| Browser check difficulty | About 1 second, up to about 4 seconds while many checks are requested |

Loopback addresses are exempt.

## Personal data

TeamPaste sends nothing outside: no telemetry, no third-party request from the page. The provider of `oidc` is contacted for sign-in only. Whoever runs the server is responsible for what it holds, under the GDPR for example:

| Data | Where | How long |
|---|---|---|
| What people share | data folder | `TEAMPASTE_TTL`, 7 days by default; 10 more minutes in the trash once deleted |
| Address of the workstation, action and file name; the account in `oidc` mode; never the content | the log of the server | as the log of the system keeps it |
| Account name of open sessions (`oidc`) | `sessions.json` | until the end of the session or sign-out |
| Cookies of the browser check, the session and the language | each browser | 30 days, the length of the session, a year at most |

The cookies are needed for the service asked for and follow nobody. Tell your team that shared content is visible to everyone and that actions are logged.

## Known limitations

These are accepted trade-offs for an internal tool:

- **One shared space.** Whatever the mode, everyone who gets in sees and can delete everything. TeamPaste is not meant for passwords or secrets.
- **On Windows, the folder decides who reads the data.** The files private to the service on Linux take the permissions of the folder TeamPaste stands in: keep it in a personal folder, not in one every account of the computer can open.
- **No authentication by default.** With `TEAMPASTE_AUTH=none`, everyone on an allowed network gets in.
- **The shared password names no one.** The log shows an address, not a person. When someone leaves, change the password: everyone signs in again.
- **A disabled account keeps its session** until `TEAMPASTE_SESSION` ends, 12 hours by default with `oidc`: TeamPaste asks the provider at sign-in only. To cut access at once, change `TEAMPASTE_OIDC_ALLOW` or `TEAMPASTE_OIDC_GROUPS`, or delete `sessions.json` while TeamPaste is stopped: everyone signs in again.
- **Signing out is local to TeamPaste.** The session at the provider stays open, and on a shared workstation the next "Sign in" may go through without a question. Close the provider's session or the Windows session too.
- **The signature of the ID token is not checked.** TeamPaste reads the token straight from the provider over a TLS connection whose certificate it verifies, which OpenID Connect Core (3.1.3.7, point 6) accepts in its place. A token that arrives any other way is never read. Trust therefore rests on the certificate authorities of the server.
- **The account name in the log is as good as the provider's.** Without a verified address, TeamPaste shows and logs `preferred_username`, `email` or `name` as received. That name opens no access, but where people edit their own profile, they choose it.
- **Entra ID addresses can change.** `TEAMPASTE_OIDC_ALLOW` compares `preferred_username`, which Microsoft advises against for access decisions: a renamed account loses access, a reassigned name gives it, and a guest's name comes from outside the tenant. Prefer assignment, an application role or groups.
- **Sign-ins under way are limited to 10,000** for the whole server, the oldest leaving first. A thousand or so allowed addresses acting together could push out those of others, who would have to start again; sessions already open are not affected.
- **Another service on the same host name can plant a cookie.** Browsers share cookies between the ports of a host, and a sibling host (`other.example.lan`) can set some for the whole domain, over plain HTTP too. Whoever controls one can make a browser work in a session of their own: the log then shows the wrong account. No access is gained. Give TeamPaste a host name of its own, under a domain whose other hosts you trust, and HTTPS.
- **The token is shared and opens every mode.** Whoever holds `TEAMPASTE_TOKEN` has the access of the page, from allowed networks, without a password or an account. Over plain HTTP it can be read on the network, and TeamPaste says so at start: with a token, turn on HTTPS.
- **`Environment=` is not secret.** `systemctl show teampaste` reveals it to every local user of the server. The password and the client secret have a `_FILE` variant for `LoadCredential=`; the token does not, so put it in a root-only file named by `EnvironmentFile=` if other people have a session on the server.
- **Clear-text HTTP by default** when no one signs in, because HTTPS takes a certificate the workstations trust. On a network that is not fully trusted, turn it on.
- **No HSTS.** TeamPaste does not tell browsers to use HTTPS only: they would apply it to every service of the same host name, on any port. Share the full `https://` address, in a bookmark for example.
- **The browser check** stops scanners and simple bots, not a person with a browser on an allowed network, nor a script written for TeamPaste: such a script solves it in a fraction of a second and gets a 30-day pass. The shield and the 10-minute bin limit what either can do. Command-line tools (`curl`, PowerShell) have access only through `TEAMPASTE_TOKEN`, when it is set.
- **Limits are per IP address.** Clients behind one NAT share them. Addresses cannot be spoofed over TCP, but an IPv6 workstation can hold many addresses: allow only the IPv6 prefixes you need, or none.
- **`private` is broad.** It includes `100.64.0.0/10`, used by VPNs such as Tailscale and by carrier-grade NAT. On a server that sees operator addresses, list the real subnets in `TEAMPASTE_ALLOW`.
- **Disk use** can reach about twice `TEAMPASTE_MAX_STORAGE` for up to 10 minutes: shared files and the bin are each capped at the quota. Restoring never brings shared files above the quota.
- **Delete for good** removes an entry from TeamPaste at once; the disk blocks are not overwritten.
- **Logs** hold one line per action with the client address, the account in `oidc` mode, file names and sizes, never contents, passwords or tokens (`journalctl -u teampaste`).

## HTTPS

Use a certificate the workstations trust, for example one issued by the internal certificate authority, placed in `/etc/teampaste/`. Add with `sudo systemctl edit teampaste`, then `sudo systemctl restart teampaste`:

```ini
[Service]
LoadCredential=tls.crt:/etc/teampaste/teampaste.crt
LoadCredential=tls.key:/etc/teampaste/teampaste.key
Environment=TEAMPASTE_TLS_CERT=%d/tls.crt TEAMPASTE_TLS_KEY=%d/tls.key
```

The address becomes `https://<server-name>:789`. With Docker, the same files go through `secrets:` ([example](docs/sign-in.md#shared-password)).

To try it without an authority, a self-signed certificate does, with a warning in every browser:

```bash
sudo mkdir -p /etc/teampaste
sudo openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=teampaste.example.lan" \
  -addext "subjectAltName=DNS:teampaste.example.lan,IP:192.168.1.10" \
  -keyout /etc/teampaste/teampaste.key -out /etc/teampaste/teampaste.crt
```

## Deployment advice

1. **Server placement:** put the server on an internal VLAN, such as the IT or staff VLAN. Never in a DMZ, never behind a port forward from the Internet.
2. **Allowed networks:** set `TEAMPASTE_ALLOW` to the VLANs that need TeamPaste, for example wired staff, staff Wi-Fi and VPN: `TEAMPASTE_ALLOW=127.0.0.0/8,10.0.10.0/24,10.0.20.0/24,10.8.0.0/24`. Leave out guest Wi-Fi, IoT devices, printers and cameras.
3. **Firewall:** allow the TeamPaste port only from those same VLANs, both on the inter-VLAN firewall and with `ufw` on the server (one `ufw allow from <subnet> to any port 789 proto tcp` per VLAN). Each one covers a mistake in the other.
4. **Stable address:** a fixed IP or a DHCP reservation, and an internal DNS name such as `teampaste.example.lan`, added to `TEAMPASTE_HOSTS`. Workstations then get an address that is easy to remember.
5. **HTTPS:** required to sign in, recommended in any case as soon as workstations connect over Wi-Fi, with a certificate from the internal certificate authority for that DNS name (see [HTTPS](#https)).
6. **Sign-in:** if people who should not see the content share the allowed networks, set `TEAMPASTE_AUTH` ([guide](docs/sign-in.md)). With `oidc`, the server also needs DNS and outgoing HTTPS to the provider.
7. **Service:** run TeamPaste with the provided unit `deploy/teampaste.service`: unprivileged, read-only system, private data.
8. **Updates:** read the changelog, then `git pull`; `main` only takes changes that passed every check.
9. **No reverse proxy on the same machine:** every client would then come from `127.0.0.1`, which the network allowlist accepts and the shield exempts. A proxy that rewrites `Host` also makes every action fail the origin check. TeamPaste serves HTTPS itself: a proxy is not needed.
10. **Backup:** everything lives in the data directory (`/var/lib/teampaste`): `clips.json` and `deleted.json` are replaced atomically, so a copy at any time is consistent. `secret` keeps browser passes valid and salts the check that the password has not changed: without it, each browser passes the one-second check again and, with `TEAMPASTE_AUTH=password`, everyone signs in again. `sessions.json` holds who is signed in, account names included, and no usable session: leave it out, everyone just signs in again. Keep copies as private as the folder, and keep `/etc/teampaste/` (password, client secret, TLS key) apart from them.
