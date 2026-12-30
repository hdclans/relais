# Installation et réglages

**Français**, [English](installation.md)

La bêta de la 1.2.0 est aussi proposée en un seul fichier à télécharger et à lancer, sur la page [Releases](https://github.com/hdclans/teampaste/releases) (`teampaste.pyz`, `teampaste.exe` pour Windows), et en image Docker prête à l'emploi, `ghcr.io/hdclans/teampaste:1.2.0-beta.1`.

Prérequis : serveur Linux avec Python 3.9 ou plus récent et systemd, ou Docker. Le `python3` de toute distribution maintenue convient, celui de RHEL 9 et de ses dérivés compris.

## Service Linux

```bash
sudo git clone https://github.com/hdclans/teampaste.git /opt/teampaste
sudo cp /opt/teampaste/deploy/teampaste.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now teampaste
```

L'interface est ensuite accessible à l'adresse `http://<ip-du-serveur>:789` depuis tout poste du réseau. À la première visite, une vérification automatique d'environ une seconde précède l'ouverture de l'application.

Si le pare-feu `ufw` est actif, le port s'ouvre au réseau local (sous-réseau à adapter) :

```bash
sudo ufw allow from 192.168.1.0/24 to any port 789 proto tcp
```

## Mise à jour

Le service (ce qui change : [journal des versions](../CHANGELOG.md)) :

```bash
sudo git -C /opt/teampaste pull
sudo systemctl restart teampaste
```

## Avec Docker

```bash
git clone https://github.com/hdclans/teampaste.git && cd teampaste
docker compose up -d
```

Les réglages vont dans un fichier `.env` à côté de `compose.yaml`, par exemple `TEAMPASTE_LANG=en` ou `TEAMPASTE_HOSTS=teampaste,teampaste.lan` : dans le conteneur, le nom de la machine n'est pas celui du serveur, donc les noms tapés dans la barre d'adresse sont à déclarer (les adresses IP marchent toujours). Les données restent dans le volume `teampaste-data`. Mise à jour : `git pull` puis `docker compose up -d --build`.

TeamPaste filtre et protège par adresse de poste. Docker classique la transmet ; en mode *rootless* ou avec Podman sans privilèges, tous les postes arrivent sous une même adresse et le bouclier les traiterait ensemble : y préférer le service systemd.

## Réglages

| Variable | Défaut | Rôle |
|---|---|---|
| `TEAMPASTE_PORT` | `789` | Port d'écoute |
| `TEAMPASTE_HOST` | `0.0.0.0` | Adresse d'écoute |
| `TEAMPASTE_DIR` | `./data` (`/var/lib/teampaste` avec le service) | Dossier des commandes et fichiers |
| `TEAMPASTE_MAX_UPLOAD` | `200` | Taille maximale d'un fichier, en Mo |
| `TEAMPASTE_MAX_STORAGE` | `2048` | Espace total des fichiers, en Mo |
| `TEAMPASTE_TTL` | `168` | Délai avant effacement automatique, en heures (`0` = jamais) |
| `TEAMPASTE_ALLOW` | `private` | Réseaux autorisés : `private` (réseaux locaux et VPN), liste CIDR ou `any` |
| `TEAMPASTE_HOSTS` | | Noms d'hôte supplémentaires (adresses IP et nom de la machine déjà acceptés) |
| `TEAMPASTE_LANG` | `auto` | Langue de l'interface : `auto` (celle du navigateur, avec un bouton pour en changer ; français s'il ne demande ni l'un ni l'autre), `fr` ou `en` (celle-là seulement) |
| `TEAMPASTE_TLS_CERT` | | Certificat PEM : active le HTTPS ([mise en place](../SECURITY.md#https)) |
| `TEAMPASTE_TLS_KEY` | | Clé privée PEM, si elle n'est pas dans le certificat |
| `TEAMPASTE_TOKEN` | | Jeton facultatif pour les scripts, 16 caractères au moins ([usage](command-line.fr.md)) |
| `TEAMPASTE_AUTH` | `none` | [Connexion](sign-in.fr.md) : `none`, `password` ou `oidc` |

Avec le service, les réglages s'ajoutent par `sudo systemctl edit teampaste`, puis `sudo systemctl restart teampaste` :

```ini
[Service]
Environment=TEAMPASTE_ALLOW=127.0.0.0/8,192.168.1.0/24
```
