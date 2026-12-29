<div align="center">
  <img src="web/static/logo.svg" width="88" alt="TeamPaste">
  <h1>TeamPaste</h1>
  <p><strong>The shared clipboard of a team, on its own network.</strong></p>
  <p>Paste a text, a command, a screenshot or a file on one PC, copy it on another. A browser is enough: nothing to install on the workstations.</p>
  <p>
    <img src="https://img.shields.io/badge/version-1.1.0-bb3b77" alt="version 1.1.0">
    <img src="https://img.shields.io/badge/python-3.9%2B-3b3f46" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/license-MIT-3b3f46" alt="MIT license">
  </p>
  <p><strong>English</strong>, <a href="README.fr.md">français</a></p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshot.en.png">
    <img src="docs/demo.en.webp" alt="Two PCs side by side: a command, then a picture, sent on the left and copied or opened on the right" width="860">
  </picture>
</p>

## Why TeamPaste

- Replaces the e-mail, chat message or USB stick used to move a text or a picture from one PC to the next
- One space common to everyone, live on every open page, no account needed
- One server to install and update, in pure Python, without any dependency or telemetry
- Sign-in on request: a shared password or the company accounts
- Works even without Internet
- Files and screenshots dropped, picked or pasted with Ctrl+V over the files column
- Deletions can be undone for 10 minutes

<p align="center">
  <img src="docs/screenshot.en.png" alt="TeamPaste interface" height="380">
  <img src="docs/screenshot-mobile.en.png" alt="TeamPaste on mobile" height="380">
</p>

## TeamPaste or LocalSend?

[LocalSend](https://github.com/localsend/localsend) is an excellent, more widely used tool for a different need.

| | TeamPaste | LocalSend |
|---|---|---|
| Made for | A space the whole team reads | A transfer from one device to another |
| On each device | A browser | The LocalSend app, or its web page for occasional use |
| Server | One, on Linux or Docker | None |
| Firewall | One port, on the server | Port 53317 open to incoming connections on the devices |
| Content | Stays available to everyone, 7 days by default | Goes to the device that receives it |
| Encryption | Once a [certificate](SECURITY.md#https) is set up | Built in |

LocalSend suits personal devices, a transfer to one person or a place without a server. TeamPaste suits company PCs where nothing may be installed, or a text everyone needs.

## Installation

The next version will also come as one file to download and run (`teampaste.pyz`, `teampaste.exe` for Windows) and as a ready container image.

Version 1.1.0 still bears the former name of TeamPaste, Relais: its commands below do too, and its settings start with `RELAIS_` instead of `TEAMPASTE_`. Updating to the next version will keep the settings and the data.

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
git clone https://github.com/hdclans/teampaste.git && cd teampaste
TEAMPASTE_PORT=8080 python3 -m teampaste
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `TEAMPASTE_PORT` | `789` | Listening port |
| `TEAMPASTE_HOST` | `0.0.0.0` | Listening address |
| `TEAMPASTE_DIR` | `./data` (`/var/lib/teampaste` with the service) | Commands and files folder |
| `TEAMPASTE_MAX_UPLOAD` | `200` | Maximum size of one file, in MB |
| `TEAMPASTE_MAX_STORAGE` | `2048` | Total file space, in MB |
| `TEAMPASTE_TTL` | `168` | Hours before automatic deletion (`0` = never) |
| `TEAMPASTE_ALLOW` | `private` | Allowed networks: `private` (local and VPN ranges), CIDR list or `any` |
| `TEAMPASTE_HOSTS` | | Extra host names (IP addresses and the machine name are always accepted) |
| `TEAMPASTE_LANG` | `auto` | Interface language: `auto` (the browser's, with a switch in the page; French when it asks for neither), `fr` or `en` (that one only). In 1.1.0: `fr` (default) or `en` |
| `TEAMPASTE_TLS_CERT` | | PEM certificate: turns on HTTPS ([setup](SECURITY.md#https)) |
| `TEAMPASTE_TLS_KEY` | | PEM private key, when it is not in the certificate |
| `TEAMPASTE_TOKEN` | | Optional token for scripts, at least 16 characters ([usage](#command-line)) |
| `TEAMPASTE_AUTH` | `none` | [Sign-in](#sign-in): `none`, `password` or `oidc` |

With the service, settings go in `sudo systemctl edit teampaste`, followed by `sudo systemctl restart teampaste`:

```ini
[Service]
Environment=TEAMPASTE_ALLOW=127.0.0.0/8,192.168.1.0/24
```

## Sign-in

No account is needed by default. To choose who gets in, set `TEAMPASTE_AUTH`:

| `TEAMPASTE_AUTH` | Who gets in |
|---|---|
| `none` (default) | any browser on an allowed network |
| `password` | whoever knows the shared password |
| `oidc` | company accounts: Microsoft Entra ID, Google, Keycloak or any OpenID Connect provider |

`password` and `oidc` need HTTPS. Settings and setup, step by step: [sign-in guide](docs/sign-in.md).

## Command line

For a script or a workstation without a browser (a freshly installed PC, a server), TeamPaste accepts a token in place of the browser check and of the sign-in. It is optional: without it, nothing changes. Generate it once, for example with `openssl rand -hex 16`, then add it with `sudo systemctl edit teampaste`:

```ini
[Service]
Environment=TEAMPASTE_TOKEN=<token>
```

PowerShell:

```powershell
$h = @{ Authorization = "Bearer <token>" }
irm http://teampaste:789/raw -Headers $h                                   # latest command
irm http://teampaste:789/clip -Method Post -Headers $h -Body "Get-Disk" -ContentType "text/plain; charset=utf-8"
irm "http://teampaste:789/up?name=report.txt" -Method Post -Headers $h -InFile .\report.txt
irm http://teampaste:789/f/report.txt -Headers $h -OutFile report.txt
```

curl:

```bash
curl -H "Authorization: Bearer <token>" http://teampaste:789/raw
curl -H "Authorization: Bearer <token>" --data-binary @script.sh http://teampaste:789/clip
curl -H "Authorization: Bearer <token>" --data-binary @report.txt "http://teampaste:789/up?name=report.txt"
curl -H "Authorization: Bearer <token>" -O http://teampaste:789/f/report.txt
```

The token gives the same access as the page, from allowed networks only and in every sign-in mode. Keep it out of shared scripts; to change it, edit the variable, then `sudo systemctl restart teampaste`. Without HTTPS it travels in clear.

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

Development, tests and conventions: [CONTRIBUTING.md](CONTRIBUTING.md). A bug or an idea: [open an issue](https://github.com/hdclans/teampaste/issues/new/choose). Also: [code of conduct](CODE_OF_CONDUCT.md), [accessibility](ACCESSIBILITY.md), [security and personal data](SECURITY.md).

## Credits

TeamPaste builds on the following projects:

- **Animated background**: [RINGS](https://www.vantajs.com/?effect=rings) effect from [Vanta.js](https://github.com/tengbao/vanta) by [Teng Bao](https://github.com/tengbao), with an adapted palette, on [three.js](https://github.com/mrdoob/three.js) by [Ricardo Cabello (mrdoob)](https://github.com/mrdoob) and contributors
- **Glass panels**: [liquid-glass-react](https://github.com/rdev/liquid-glass-react) by [Max Rovensky](https://github.com/rdev)
- **Interface**: [React](https://github.com/facebook/react) (Meta) and [esbuild](https://github.com/evanw/esbuild) by [Evan Wallace](https://github.com/evanw)
- **Fonts**: [Inter](https://github.com/rsms/inter) by [Rasmus Andersson](https://github.com/rsms) and [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) by JetBrains
- **README**: layout inspired by [dither-ts](https://github.com/lilianpichard/dither-ts) by [Lilian Pichard](https://github.com/lilianpichard)

License details: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

[MIT](LICENSE)
