<div align="center">
  <img src="web/static/logo.svg" width="88" alt="Relais">
  <h1>Relais</h1>
  <p><strong>Instant command and file sharing on the internal network.</strong></p>
  <p>Python standard library only, zero dependencies, no account needed, no telemetry: nothing is loaded from the Internet.</p>
  <p>
    <img src="https://img.shields.io/badge/version-1.1.0-bb3b77" alt="version 1.1.0">
    <img src="https://img.shields.io/badge/python-3.9%2B-3b3f46" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/license-MIT-3b3f46" alt="MIT license">
  </p>
  <p><strong>English</strong>, <a href="README.fr.md">français</a></p>
  <picture>
    <source media="(max-width: 767px)" srcset="docs/demo-mobile.en.avif">
    <img src="docs/demo.en.avif" alt="Demo: a command is typed, sent and copied, a file is dropped, the columns are swapped, then a deleted command is restored from the History page" width="860">
  </picture>
</div>

## Why Relais

- Text and files shared instantly
- Live communication between workstations
- Common to everyone, no account needed
- Sign-in on request: a shared password or the company accounts
- Works even without Internet
- Files dropped by drag and drop or Ctrl+V
- Deletions can be undone for 10 minutes
- Installed in a few commands

<p align="center">
  <img src="docs/screenshot.en.png" alt="Relais interface" height="380">
  <img src="docs/screenshot-mobile.en.png" alt="Relais on mobile" height="380">
</p>

## Installation

Requirements: a Linux server with Python 3.9 or later and systemd, or Docker. The `python3` of any maintained distribution works, RHEL 9 and its derivatives included.

```bash
sudo git clone --branch v1.1.0 https://github.com/hdclans/relais.git /opt/relais
sudo cp /opt/relais/deploy/relais.service /etc/systemd/system/
sudo sed -i 's/RELAIS_LANG=fr/RELAIS_LANG=en/' /etc/systemd/system/relais.service   # English interface
sudo systemctl daemon-reload
sudo systemctl enable --now relais
```

The interface is then available at `http://<server-ip>:789` from any workstation on the network. On the first visit, an automatic check of about one second runs before the application opens.

If the `ufw` firewall is active, open the port to the local network (adapt the subnet):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 789 proto tcp
```

**Update** to a version listed in the [changelog](CHANGELOG.md):

```bash
sudo git -C /opt/relais fetch --tags
sudo git -C /opt/relais checkout v1.1.0
sudo systemctl restart relais
```

**With Docker**, instead of the service:

```bash
git clone --branch v1.1.0 https://github.com/hdclans/relais.git && cd relais
docker compose up -d
```

Settings go in a `.env` file next to `compose.yaml`, for example `RELAIS_LANG=en` or `RELAIS_HOSTS=relais,relais.lan`: inside the container the machine name is not the server's, so the names typed in the address bar must be listed (IP addresses always work). Data stays in the `relais-data` volume. Update: `git checkout <version>`, then `docker compose up -d --build`.

Relais filters and protects by workstation address. Standard Docker passes it through; in *rootless* mode or with unprivileged Podman, every workstation arrives under one address and the shield would treat them as one: prefer the systemd service there.

**Quick try**, without installing:

```bash
git clone https://github.com/hdclans/relais.git && cd relais
RELAIS_LANG=en RELAIS_PORT=8080 python3 -m relais
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `RELAIS_PORT` | `789` | Listening port |
| `RELAIS_HOST` | `0.0.0.0` | Listening address |
| `RELAIS_DIR` | `./data` (`/var/lib/relais` with the service) | Commands and files folder |
| `RELAIS_MAX_UPLOAD` | `200` | Maximum size of one file, in MB |
| `RELAIS_MAX_STORAGE` | `2048` | Total file space, in MB |
| `RELAIS_TTL` | `168` | Hours before automatic deletion (`0` = never) |
| `RELAIS_ALLOW` | `private` | Allowed networks: `private` (local and VPN ranges), CIDR list or `any` |
| `RELAIS_HOSTS` | | Extra host names (IP addresses and the machine name are always accepted) |
| `RELAIS_LANG` | `fr` | Interface language: `fr` or `en` |
| `RELAIS_TLS_CERT` | | PEM certificate: turns on HTTPS ([setup](SECURITY.md#https)) |
| `RELAIS_TLS_KEY` | | PEM private key, when it is not in the certificate |
| `RELAIS_TOKEN` | | Optional token for scripts, at least 16 characters ([usage](#command-line)) |
| `RELAIS_AUTH` | `none` | [Sign-in](#sign-in): `none`, `password` or `oidc` |
| `RELAIS_SESSION` | `720`, or `12` with `oidc` | Hours before signing in again |
| `RELAIS_PASSWORD` | | Shared password, at least 10 characters, for `password` |
| `RELAIS_URL` | | Address typed in browsers, such as `https://relais.example.lan:789`; for `oidc` only, which requires it like the next three |
| `RELAIS_OIDC_ISSUER` | | Issuer address of the provider |
| `RELAIS_OIDC_CLIENT_ID` | | Identifier of Relais at the provider |
| `RELAIS_OIDC_CLIENT_SECRET` | | Its secret |
| `RELAIS_OIDC_ALLOW` | | Allowed addresses (`ana@example.com`) and domains (`@example.com`) |
| `RELAIS_OIDC_GROUPS` | | Allowed groups or roles |

`RELAIS_PASSWORD_FILE` and `RELAIS_OIDC_CLIENT_SECRET_FILE` name a file that holds the value instead. An empty sign-in variable counts as unset.

With the service, settings go in `sudo systemctl edit relais`, followed by `sudo systemctl restart relais`:

```ini
[Service]
Environment=RELAIS_ALLOW=127.0.0.0/8,192.168.1.0/24
```

## Sign-in

No account is needed by default: any browser on an allowed network gets in. `RELAIS_AUTH` asks for more, on every workstation at once:

| `RELAIS_AUTH` | Who gets in | Identity in the log |
|---|---|---|
| `none` (default) | any browser on an allowed network | address |
| `password` | whoever knows the shared password | address |
| `oidc` | company accounts: Microsoft Entra ID, Google, Keycloak or any OpenID Connect provider | address and account |

In every mode, whoever gets in shares the same space, the network and browser checks stay in front, and `RELAIS_TOKEN` keeps working for scripts. A session ends after `RELAIS_SESSION` hours or with the sign-out icon, top right of the page. Changing the password, the provider or who is allowed signs everyone out. A setting that is missing or contradicts another stops the start, with the reason in the log (`journalctl -u relais`).

### Shared password

At least 10 characters. Without HTTPS it travels in clear: [turn HTTPS on](SECURITY.md#https) first.

**With the service**, write it in a file that only root can read:

```bash
sudo install -D -m 600 /dev/null /etc/relais/password
sudoedit /etc/relais/password
```

Then `sudo systemctl edit relais`, followed by `sudo systemctl restart relais`:

```ini
[Service]
LoadCredential=password:/etc/relais/password
Environment=RELAIS_AUTH=password RELAIS_PASSWORD_FILE=%d/password
```

`RELAIS_PASSWORD` works too, but `systemctl show relais` reveals what `Environment=` holds to every local user of the server.

**With Docker**, create the same file and give it to the user of the container (`sudo chown 10001 /etc/relais/password`), then create `compose.override.yaml` next to `compose.yaml`. `docker compose up -d` reads both:

```yaml
services:
  relais:
    environment:
      RELAIS_AUTH: password
      RELAIS_PASSWORD_FILE: /run/secrets/relais_password
    secrets: [relais_password]
secrets:
  relais_password:
    file: /etc/relais/password
```

Shorter but less protected: `RELAIS_AUTH=password` and `RELAIS_PASSWORD='<password>'` in `.env`, single quotes included, since Compose replaces `$` outside them. `docker inspect` then shows the password.

### Microsoft Entra ID

Two conditions: [HTTPS](SECURITY.md#https) under the name typed in browsers, and a server and workstations that reach `login.microsoftonline.com`. In the [Microsoft Entra admin center](https://entra.microsoft.com):

1. **Entra ID > App registrations > New registration**: a name, the account type **Single tenant only**, then **Register**. The overview page shows the application (client) ID and the directory (tenant) ID.
2. **Authentication > Add Redirect URI > Web**: `https://relais.example.lan:789/auth/callback`. It is `RELAIS_URL` followed by `/auth/callback`, port included.
3. **Certificates & secrets > Client secrets > New client secret**: copy the value at once, it is shown only once. A secret lasts 24 months at most: note its end date, nobody signs in after it until a new one is in place.
4. Decide [who gets in](#who-gets-in).

Write the secret in `/etc/relais/oidc-secret`, like the password above, then `sudo systemctl edit relais`, followed by `sudo systemctl restart relais`:

```ini
[Service]
LoadCredential=oidc-secret:/etc/relais/oidc-secret
Environment=RELAIS_AUTH=oidc RELAIS_URL=https://relais.example.lan:789
Environment=RELAIS_OIDC_ISSUER=https://login.microsoftonline.com/<tenant id>/v2.0
Environment=RELAIS_OIDC_CLIENT_ID=<client id>
Environment=RELAIS_OIDC_CLIENT_SECRET_FILE=%d/oidc-secret
```

With Docker, the client secret, the certificate and its key go through `secrets:` like the password, with `RELAIS_OIDC_CLIENT_SECRET_FILE`, `RELAIS_TLS_CERT` and `RELAIS_TLS_KEY` set to their `/run/secrets/` paths.

#### Who gets in

Without any of these, every account of the tenant gets in, guests included:

- **Assignment**, with nothing to set in Relais: **Enterprise apps** > the application > **Properties** > **Assignment required?** on **Yes**, then choose people in **Users and groups**. They can no longer consent for themselves: do it once for all of them with **Permissions > Grant admin consent**. Assigning a group takes an Entra ID P1 or P2 licence and leaves out its nested groups.
- **An application role**: **App registrations** > the application > **App roles > Create app role**, for **Users/Groups**, with a value such as `Relais.User`. Give it to people in **Enterprise apps** > the application > **Users and groups**, then set `RELAIS_OIDC_GROUPS=Relais.User`.
- **Groups**: **Token configuration > Add groups claim**, then `RELAIS_OIDC_GROUPS` with their object IDs, comma-separated. Prefer **Groups assigned to the application**: beyond 200 groups Entra ID lists none of them, and Relais refuses the account.
- **Addresses**: `RELAIS_OIDC_ALLOW=ana@example.com,@partner.example` compares the sign-in name (`preferred_username`). Microsoft advises against granting access on it, because it can change: keep it for a small team.

With both `RELAIS_OIDC_GROUPS` and `RELAIS_OIDC_ALLOW`, matching either one is enough.

### Google, Keycloak and others

The variables are the same. At the provider, create a web client with a secret and the redirect address `<RELAIS_URL>/auth/callback`. `RELAIS_OIDC_ISSUER` is the `issuer` value of its `/.well-known/openid-configuration` page, to the letter.

Without `RELAIS_OIDC_ALLOW` or `RELAIS_OIDC_GROUPS`, every account of the provider gets in, and a line of the log says so at start. Google is the exception: Relais does not start without `RELAIS_OIDC_ALLOW`.

- **Google**: issuer `https://accounts.google.com`, client created on the [Clients](https://console.developers.google.com/auth/clients) page. `RELAIS_OIDC_ALLOW` is required, because Google signs in any Google account. It accepts Google Workspace accounts and `gmail.com` addresses, not a personal account opened with a company address. Google only accepts a redirect address under a public domain: `relais.example.com`, not `relais.example.lan`.
- **Keycloak**: issuer `https://<server>/realms/<realm>`, client with **Client authentication** on. `RELAIS_OIDC_GROUPS` needs a mapper that adds a `groups` claim to the ID token.
- **Others** (Authentik, Okta...): `RELAIS_OIDC_ALLOW` only trusts an address the provider marks as verified (`email_verified`); `RELAIS_OIDC_GROUPS` reads the `groups` and `roles` claims.

A site without Internet needs a provider on its own network. If an internal authority signed the provider's certificate, add `Environment=SSL_CERT_FILE=/etc/relais/ca.crt`.

## Command line

For a script or a workstation without a browser (a freshly installed PC, a server), Relais accepts a token in place of the browser check and of the sign-in. It is optional: without it, nothing changes. Generate it once, for example with `openssl rand -hex 16`, then add it with `sudo systemctl edit relais`:

```ini
[Service]
Environment=RELAIS_TOKEN=<token>
```

PowerShell:

```powershell
$h = @{ Authorization = "Bearer <token>" }
irm http://relais:789/raw -Headers $h                                   # latest command
irm http://relais:789/clip -Method Post -Headers $h -Body "Get-Disk" -ContentType "text/plain; charset=utf-8"
irm "http://relais:789/up?name=report.txt" -Method Post -Headers $h -InFile .\report.txt
irm http://relais:789/f/report.txt -Headers $h -OutFile report.txt
```

curl:

```bash
curl -H "Authorization: Bearer <token>" http://relais:789/raw
curl -H "Authorization: Bearer <token>" --data-binary @script.sh http://relais:789/clip
curl -H "Authorization: Bearer <token>" --data-binary @report.txt "http://relais:789/up?name=report.txt"
curl -H "Authorization: Bearer <token>" -O http://relais:789/f/report.txt
```

The token gives the same access as the page, from allowed networks only and in every sign-in mode. Keep it out of shared scripts; to change it, edit the variable, then `sudo systemctl restart relais`. Without HTTPS it travels in clear.

## Security

Access limited to the local network, protected against passing bots and abuse, with an optional [sign-in](#sign-in). Without HTTPS, do not share passwords through it. Deployment advice (VLAN, firewall, HTTPS) and protections in detail: [SECURITY.md](SECURITY.md).

## Stack

<p>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB" alt="React">
  <img src="https://img.shields.io/badge/three.js-r134-000000?logo=threedotjs&logoColor=white" alt="three.js">
  <img src="https://img.shields.io/badge/Vanta.js-RINGS-bb3b77" alt="Vanta.js">
  <img src="https://img.shields.io/badge/liquid--glass--react-1.1-3b3f46" alt="liquid-glass-react">
  <img src="https://img.shields.io/badge/esbuild-0.28-FFCF00?logo=esbuild&logoColor=black" alt="esbuild">
</p>

## Contributing

Development, tests and conventions: [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

Relais builds on the following projects:

- **Animated background**: [RINGS](https://www.vantajs.com/?effect=rings) effect from [Vanta.js](https://github.com/tengbao/vanta) by [Teng Bao](https://github.com/tengbao), with an adapted palette, on [three.js](https://github.com/mrdoob/three.js) by [Ricardo Cabello (mrdoob)](https://github.com/mrdoob) and contributors
- **Glass panels**: [liquid-glass-react](https://github.com/rdev/liquid-glass-react) by [Max Rovensky](https://github.com/rdev)
- **Interface**: [React](https://github.com/facebook/react) (Meta) and [esbuild](https://github.com/evanw/esbuild) by [Evan Wallace](https://github.com/evanw)
- **Fonts**: [Inter](https://github.com/rsms/inter) by [Rasmus Andersson](https://github.com/rsms) and [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) by JetBrains
- **README**: layout inspired by [dither-ts](https://github.com/lilianpichard/dither-ts) by [Lilian Pichard](https://github.com/lilianpichard)

License details: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

[MIT](LICENSE)
