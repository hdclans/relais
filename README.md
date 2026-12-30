<div align="center">
  <img src="web/static/logo.svg" width="88" alt="TeamPaste">
  <h1>TeamPaste</h1>
  <p><strong>The shared clipboard of a team, on its own network.</strong></p>
  <p>Paste a text, a command, a screenshot or a file on one PC, copy it on another. A browser is enough: nothing to install on the workstations.</p>
  <p>
    <img src="https://img.shields.io/badge/version-1.2.0--beta.1-bb3b77" alt="version 1.2.0-beta.1">
    <img src="https://img.shields.io/badge/python-3.9%2B-3b3f46" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/license-MIT-3b3f46" alt="MIT license">
  </p>
  <p><strong>English</strong>, <a href="README.fr.md">français</a></p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshot.en.png">
    <source media="(max-width: 767px)" srcset="docs/demo-mobile.en.webp">
    <img src="docs/demo.en.webp" alt="Two PCs: a command, then a picture, sent on one and copied or opened on the other" width="860">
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

## In everyday work

- **A command found on one PC, needed on another.** Paste it, press Enter, copy it on the other side. No retyping, no typo.
- **A screenshot for a colleague.** Ctrl+V on the page: it appears on every screen, with a preview.
- **A freshly installed PC, with no account or mailbox yet.** Open the page, fetch the script or the driver.
- **The information everyone asks for.** It stays on the page for a week, then clears itself.
- **Something deleted too fast.** It waits 10 minutes in the trash.

<p align="center">
  <img src="docs/screenshot.en.png" alt="TeamPaste interface" height="380">
  <img src="docs/screenshot-mobile.en.png" alt="TeamPaste on mobile" height="380">
</p>

## Try it

With Python 3.9 or later:

```bash
git clone https://github.com/hdclans/teampaste.git && cd teampaste
TEAMPASTE_PORT=8080 python3 -m teampaste
```

Then open `http://localhost:8080`.

## Installation

On a Linux server, as a service:

```bash
sudo git clone https://github.com/hdclans/teampaste.git /opt/teampaste
sudo cp /opt/teampaste/deploy/teampaste.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now teampaste
```

Or with Docker: `docker compose up -d` in the cloned folder.

TeamPaste is then at `http://<server-ip>:789` for every workstation on the network. Without [HTTPS](SECURITY.md#https), do not share passwords through it.

Nothing to clone with the beta of 1.2.0: `teampaste.exe` for Windows and `teampaste.pyz` for any computer with Python are on the [Releases](https://github.com/hdclans/teampaste/releases) page. Start the file, it prints the address to open.

## Sign-in

No account is needed by default. To choose who gets in, set `TEAMPASTE_AUTH`:

| `TEAMPASTE_AUTH` | Who gets in |
|---|---|
| `none` (default) | any browser on an allowed network |
| `password` | whoever knows the shared password |
| `oidc` | company accounts: Microsoft Entra ID, Google, Keycloak or any OpenID Connect provider |

`password` and `oidc` need HTTPS. Settings and setup, step by step: [sign-in guide](docs/sign-in.md).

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

## Documentation

- [Installation and settings](docs/installation.md): firewall, updates, Docker, every setting
- [Sign-in](docs/sign-in.md): shared password, Microsoft Entra ID, Google, Keycloak
- [Command line](docs/command-line.md): send and fetch from PowerShell or curl
- [Security](SECURITY.md): protections, HTTPS, personal data
- [Changelog](CHANGELOG.md)

## Contributing

A bug or an idea: [open an issue](https://github.com/hdclans/teampaste/issues/new/choose). To change the code: [CONTRIBUTING.md](CONTRIBUTING.md). Also: [code of conduct](CODE_OF_CONDUCT.md), [accessibility](ACCESSIBILITY.md).

## Built with

<p>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB" alt="React">
  <img src="https://img.shields.io/badge/three.js-r134-000000?logo=threedotjs&logoColor=white" alt="three.js">
  <img src="https://img.shields.io/badge/Vanta.js-RINGS-bb3b77" alt="Vanta.js">
  <img src="https://img.shields.io/badge/liquid--glass--react-1.1-3b3f46" alt="liquid-glass-react">
  <img src="https://img.shields.io/badge/esbuild-0.28-FFCF00?logo=esbuild&logoColor=black" alt="esbuild">
</p>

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
