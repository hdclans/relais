# Sign-in modes

Status: in place since 1.1.0. This is the contract between the modules; the user documentation is in docs/sign-in.md and SECURITY.md.

## Goal

TeamPaste stays open by default, and an administrator who needs more can ask for a shared password or for the company accounts (Microsoft Entra ID, Google, Keycloak, Authentik, Okta: any OpenID Connect provider).

| `TEAMPASTE_AUTH` | Who gets in | Identity in the log |
|---|---|---|
| `none` (default) | any browser on an allowed network, exactly as in 1.0.0 | address |
| `password` | whoever knows the one shared password | address |
| `oidc` | accounts the provider signs in, narrowed by address, domain or group | address and account |

Rules that hold in every mode:

- An install that sets none of the new variables behaves as in 1.0.0, to the byte on `/api`, `/raw`, `/events`.
- The server stays standard library only, Python 3.9 compatible.
- The network allowlist, host check, origin check, shield and browser check stay in front. Signing in comes after them, never instead of them.
- `TEAMPASTE_TOKEN` keeps working for scripts in every mode.
- A setting that would leave the server more open than its administrator believes stops the start with a `ConfigError`.

Out of scope: per-user rights, separate spaces, LDAP binds (Active Directory goes through Entra ID, AD FS or Keycloak), several modes at once, single logout at the provider.

## Settings (`config.py`)

An empty value counts as unset (Compose passes empty strings).

| Variable | Field | Rule |
|---|---|---|
| `TEAMPASTE_AUTH` | `auth: str = "none"` | `none`, `password` or `oidc` |
| `TEAMPASTE_PASSWORD`, `TEAMPASTE_PASSWORD_FILE` | `password: str \| None`, `repr=False` | required by `password`; `MIN_PASSWORD` = 10 characters or more; the file loses its final newline only; both set: refused |
| `TEAMPASTE_SESSION` | `session: float` (seconds) | hours, above 0; default 720 (`password`) or 12 (`oidc`) |
| `TEAMPASTE_URL` | `url: str \| None` | required by `oidc`, refused elsewhere: the address typed in browsers, scheme and host with an optional port, nothing after (a final `/` is dropped); `https` unless the host is loopback; its host name joins `host_names` |
| `TEAMPASTE_OIDC_ISSUER` | `oidc_issuer` | required by `oidc`; `https` unless loopback; compared exactly with the provider's answer |
| `TEAMPASTE_OIDC_CLIENT_ID` | `oidc_client_id` | required by `oidc` |
| `TEAMPASTE_OIDC_CLIENT_SECRET`, `..._FILE` | `oidc_client_secret`, `repr=False` | required by `oidc`; both set: refused |
| `TEAMPASTE_OIDC_ALLOW` | `oidc_allow: frozenset` | addresses (`ana@corp.fr`) and domains (`@corp.fr`), comma-separated, lower-cased; anything else is refused |
| `TEAMPASTE_OIDC_GROUPS` | `oidc_groups: frozenset` | group or role values, comma-separated, exact |

Refused at start: a password, an issuer or any other variable of a mode while `TEAMPASTE_AUTH` names another one (`TEAMPASTE_SESSION` excepted); a `TEAMPASTE_OIDC_*` name that is not in the table, since a misspelt `TEAMPASTE_OIDC_ALLOW` would let everyone in; a list that holds no name (`,`); the Entra ID shared tenants (`common`, `organizations`, `consumers`), which let any Microsoft account in; Google (`https://accounts.google.com`) without `TEAMPASTE_OIDC_ALLOW`, for the same reason.

Both modes need HTTPS: without `TEAMPASTE_TLS_CERT` the start is refused, unless `TEAMPASTE_HOST` is a loopback address, from where nothing reaches the network. `oidc` without `TEAMPASTE_OIDC_ALLOW` nor `TEAMPASTE_OIDC_GROUPS` starts with one line saying that every account of the issuer has access.

## Sessions (`auth.py`)

```python
class Sessions:
    def __init__(self, path, ttl, fingerprint): ...   # loads path; another fingerprint or a damaged file: starts empty
    def create(self, user="") -> str                  # random token for the cookie
    def find(self, token) -> str | None               # the user ("" in password mode), None when unknown or expired
    def revoke(self, token) -> None
    def prune(self) -> None
def fingerprint(config) -> str                        # changes with anything that decides who gets in
def password_matches(config, given: bytes) -> bool    # constant time
```

- `data/sessions.json`, mode 0600, replaced atomically, holds SHA-256 digests of the tokens: the file does not open a session.
- The end is fixed at sign-in, never pushed back, so an account disabled at the provider is out within `TEAMPASTE_SESSION`.
- Changing the password, the provider, the client or an allow list signs everyone out. The fingerprint of a password is slow to compute (PBKDF2) and salted by `data/secret`: a stolen backup is no shortcut to guess it, and losing `secret` signs everyone out in mode `password`.
- At most `MAX_SESSIONS` = 5000, the oldest leaves first.
- `Server.sessions` is `None` in mode `none`, whose start deletes `data/sessions.json`: sessions do not come back with the password. Pruned by `Server.maintain`.

## OpenID Connect (`oidc.py`)

Authorization code flow with PKCE (S256), a confidential client, scopes `openid profile email`.

```python
class ProviderDown(Exception): ...   # unreachable, or an answer that is not OpenID Connect
class LoginRefused(Exception): ...   # .user is set when the account is known but not allowed
class Provider:
    def __init__(self, issuer, client_id, client_secret, redirect_uri, allow=frozenset(), groups=frozenset()): ...
    label: str                                         # "Microsoft", "Google", or the issuer's host name
    brand: str                                         # "microsoft", "google" or "other": its logo
    def start(self) -> tuple[str, str]                 # (state, address to send the browser to)
    def finish(self, params, browser_state) -> str     # the user to show and log
    def prune(self) -> None
```

- Discovery on first use, kept an hour, never at start: TeamPaste starts without the provider. `issuer` must equal the setting; every endpoint must be `https` (loopback excepted).
- Requests: 10 s, 1 MB at most, no redirect followed, system certificate store (an internal authority goes through `SSL_CERT_FILE`).
- `state`, `nonce` and the PKCE verifier wait in memory, single use, 10 minutes, `MAX_LOGINS` = 10,000 at most (oldest out). `finish` wants the `state` of the address, of the memory and of the `teampaste_login` cookie to be one: a login started elsewhere cannot be finished here.
- ID token: read from the token endpoint over a verified TLS connection, which OpenID Connect Core 3.1.3.7 (6) accepts in place of the signature. Checked: `iss`, `aud` (with `azp` when there are several), `exp`, `iat`, `nonce`, 120 s of clock drift. A token that reaches TeamPaste any other way is never read.
- Address used by `TEAMPASTE_OIDC_ALLOW`: `email` when `email_verified` is true; for an Entra ID tenant, `preferred_username`, since Entra ID sends no `email_verified`. That name belongs to the tenant but can be changed or given to someone else, so Microsoft advises against deciding on it: the documentation puts assignment, app roles and groups first. An unverified `email` never opens anything: its owner may have typed it. At Google, a verified address counts only on gmail.com or with the `hd` claim of a Workspace organisation: a personal account created with a company address outlives the job.
- `TEAMPASTE_OIDC_GROUPS` looks in the `groups` and `roles` claims. With both settings, matching either is enough. With neither, every account of the provider is accepted.
- User shown: the address above, else `preferred_username`, `email`, `name`, `sub`; printable characters only, 100 at most.

## Routes and access (`login.py`, `access.py`)

| Route | Mode | Effect |
|---|---|---|
| `GET /` without a session | password, oidc | the sign-in page (`web/login.html`), after the browser check |
| `POST /auth/password` | password | body: the password; `ok` and the session cookie, or 403 |
| `GET /auth/login` | oidc | `teampaste_login` cookie, 302 to the provider |
| `GET /auth/callback` | oidc | session cookie, 303 to `/`; or the sign-in page with the reason: 403 refused, 502 provider down |
| `POST /auth/logout` | password, oidc | ends the session on the server and drops the cookie |

A route of another mode answers 404.

- Order in `gate`: shield, network, host, static files and `/verify`, token, browser pass (`Access.gate`), then session (`Login.gate`, which extends it). Everything but `/` and the `/auth/` routes above answers 401 without a session. A 401 is not a strike (a page left open overnight gets some); a wrong password is a 403, so it is one.
- `/auth/password`, `/auth/login` and `/auth/callback` share the shield bucket `login`: 10 at once, then 1 every 20 seconds.
- In `oidc` mode, `GET /` without a session under another address than `TEAMPASTE_URL` goes to `TEAMPASTE_URL`: the provider only knows that one.
- `teampaste_session`: `HttpOnly; SameSite=Lax; Path=/`, `Max-Age` of the session, `Secure` over HTTPS or when `TEAMPASTE_URL` is `https`. `teampaste_login`: the same, `Path=/auth`, 10 minutes, dropped at the callback. `teampaste_pass` is `Secure` over HTTPS only: a browser that opens another address in clear needs it to be sent to `TEAMPASTE_URL`.
- A live page (`/events`) checks its session before each write, heartbeat included: a session that ended receives nothing more, and its stream closes within 20 seconds. Signing out wakes the streams, so the other tabs leave at once.
- The log line gains the account after the address: `10.0.0.12 ana@corp.fr clip 64 o`. Sign-in, refusal and sign-out are logged; passwords, codes and tokens never are.

## Interface

- `web/login.html` and `web/static/login.js`: a form beside a picture (`login.svg`, above the form on narrow screens; its lights move on machines with a graphics card, a shooting star crosses it now and then, nothing moves under Reduce Motion), no inline script. A password field a password manager recognises, which can be shown, or one link "Sign in with Microsoft" with the logo of the provider (`static/providers/`: Microsoft and Google as their rules ask, on a white button; a key for the others). Errors are announced (`role="alert"`), the callback address is replaced by `/` in the history.
- `index.html` carries `data-auth` and `data-user` on `<html>` (escaped). Outside mode `none` a sign-out icon stands in the top right corner, whose title names the account.
- French and English, WCAG 2.2 AA, from 320 px wide.

## Proof

- Unit tests for every rule above, a fake provider on loopback included, and the shielded rerun of the sign-in suite.
- Browser tests in the three modes, axe included.
- The Docker CI job starts Compose in `password` mode too.
- Coverage of `auth.py` and `oidc.py` at 95 % or more.
