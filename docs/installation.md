# Installation and settings

**English**, [français](installation.fr.md)

The beta of 1.2.0 also comes as one file to download and run, on the [Releases](https://github.com/hdclans/teampaste/releases) page (`teampaste.pyz`, `teampaste.exe` for Windows), and as a ready container image, `ghcr.io/hdclans/teampaste:1.2.0-beta.1`.

Requirements: a Linux server with Python 3.9 or later and systemd, or Docker. The `python3` of any maintained distribution works, RHEL 9 and its derivatives included.

## Linux service

```bash
sudo git clone https://github.com/hdclans/teampaste.git /opt/teampaste
sudo cp /opt/teampaste/deploy/teampaste.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now teampaste
```

The interface is then available at `http://<server-ip>:789` from any workstation on the network. On the first visit, an automatic check of about one second runs before the application opens.

If the `ufw` firewall is active, open the port to the local network (adapt the subnet):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 789 proto tcp
```

## Update

The service (what changed: [changelog](../CHANGELOG.md)):

```bash
sudo git -C /opt/teampaste pull
sudo systemctl restart teampaste
```

## With Docker

```bash
git clone https://github.com/hdclans/teampaste.git && cd teampaste
docker compose up -d
```

Settings go in a `.env` file next to `compose.yaml`, for example `TEAMPASTE_LANG=en` or `TEAMPASTE_HOSTS=teampaste,teampaste.lan`: inside the container the machine name is not the server's, so the names typed in the address bar must be listed (IP addresses always work). Data stays in the `teampaste-data` volume. Update: `git pull`, then `docker compose up -d --build`.

TeamPaste filters and protects by workstation address. Standard Docker passes it through; in *rootless* mode or with unprivileged Podman, every workstation arrives under one address and the shield would treat them as one: prefer the systemd service there.

## Settings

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
| `TEAMPASTE_LANG` | `auto` | Interface language: `auto` (the browser's, with a switch in the page; French when it asks for neither), `fr` or `en` (that one only) |
| `TEAMPASTE_TLS_CERT` | | PEM certificate: turns on HTTPS ([setup](../SECURITY.md#https)) |
| `TEAMPASTE_TLS_KEY` | | PEM private key, when it is not in the certificate |
| `TEAMPASTE_TOKEN` | | Optional token for scripts, at least 16 characters ([usage](command-line.md)) |
| `TEAMPASTE_AUTH` | `none` | [Sign-in](sign-in.md): `none`, `password` or `oidc` |

With the service, settings go in `sudo systemctl edit teampaste`, followed by `sudo systemctl restart teampaste`:

```ini
[Service]
Environment=TEAMPASTE_ALLOW=127.0.0.0/8,192.168.1.0/24
```
