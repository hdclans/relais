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

## Why TeamPaste

- Replaces the e-mail, chat message or USB stick used to move a text or a picture from one PC to the next
- One space for the whole team, live on every open page, without an account
- One server to install, in pure Python, that works without Internet and sends nothing outside
- A shared password or the company accounts, if you want to choose who gets in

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

The next version will also come as a single file, with a Windows program, and as a ready container image.

## Documentation

- [Installation and settings](docs/installation.md): firewall, updates, Docker, every setting
- [Sign-in](docs/sign-in.md): shared password, Microsoft Entra ID, Google, Keycloak
- [Command line](docs/command-line.md): send and fetch from PowerShell or curl
- [Security](SECURITY.md): protections, HTTPS, personal data
- [TeamPaste or LocalSend?](docs/localsend.md): which one for which need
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

The authors of these projects and their licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). README layout inspired by [dither-ts](https://github.com/lilianpichard/dither-ts) by [Lilian Pichard](https://github.com/lilianpichard).

## License

[MIT](LICENSE)
