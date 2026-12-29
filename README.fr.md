<div align="center">
  <img src="web/static/logo.svg" width="88" alt="TeamPaste">
  <h1>TeamPaste</h1>
  <p><strong>Le presse-papiers partagé de l'équipe, sur son propre réseau.</strong></p>
  <p>Coller un texte, une commande, une capture d'écran ou un fichier sur un PC, le copier sur un autre. Un navigateur suffit : rien à installer sur les postes.</p>
  <p>
    <img src="https://img.shields.io/badge/version-1.1.0-bb3b77" alt="version 1.1.0">
    <img src="https://img.shields.io/badge/python-3.9%2B-3b3f46" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/licence-MIT-3b3f46" alt="Licence MIT">
  </p>
  <p><strong>Français</strong>, <a href="README.md">English</a></p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshot.png">
    <img src="docs/demo.webp" alt="Deux PC côte à côte : une commande puis une image, envoyées à gauche, copiée ou ouverte à droite" width="860">
  </picture>
</p>

## Pourquoi TeamPaste

- Remplace l'e-mail, le message WhatsApp ou la clé USB pour passer un texte ou une image d'un PC à l'autre
- Un espace commun à tous, en direct sur chaque page ouverte, sans compte à créer
- Un seul serveur à installer et à mettre à jour, en Python seul, sans dépendance ni télémétrie
- Connexion à la demande : mot de passe commun ou comptes de l'entreprise
- Fonctionne même sans Internet
- Fichiers et captures d'écran glissés, choisis ou collés avec Ctrl+V sur la colonne des fichiers
- Suppressions annulables pendant 10 minutes

<p align="center">
  <img src="docs/screenshot.png" alt="Interface de TeamPaste" height="380">
  <img src="docs/screenshot-mobile.png" alt="TeamPaste sur mobile" height="380">
</p>

## TeamPaste ou LocalSend ?

[LocalSend](https://github.com/localsend/localsend) est un excellent outil, bien plus répandu, pour un autre besoin.

| | TeamPaste | LocalSend |
|---|---|---|
| Fait pour | Un espace que toute l'équipe consulte | Un envoi d'un appareil à un autre |
| Sur chaque appareil | Un navigateur | L'application LocalSend, ou sa page web pour un usage ponctuel |
| Serveur | Un, sous Linux ou Docker | Aucun |
| Pare-feu | Un port, sur le serveur | Port 53317 ouvert en entrée sur les appareils |
| Contenu | Reste disponible pour tous, 7 jours par défaut | Va à l'appareil qui le reçoit |
| Chiffrement | Une fois un [certificat](SECURITY.md#https) en place | D'origine |

LocalSend convient aux appareils personnels, à un envoi vers une personne ou à un lieu sans serveur. TeamPaste convient aux PC d'entreprise où rien ne peut être installé, ou à un texte dont tout le monde a besoin.

## Installation

La prochaine version sera aussi proposée en un seul fichier à télécharger et à lancer (`teampaste.pyz`, `teampaste.exe` pour Windows) et en image Docker prête à l'emploi.

La version 1.1.0 porte encore l'ancien nom de TeamPaste, Relais : ses commandes ci-dessous aussi, et ses réglages commencent par `RELAIS_` au lieu de `TEAMPASTE_`. La mise à jour vers la prochaine version gardera les réglages et les données.

Prérequis : serveur Linux avec Python 3.9 ou plus récent et systemd, ou Docker. Le `python3` de toute distribution maintenue convient, celui de RHEL 9 et de ses dérivés compris.

```bash
sudo git clone --branch v1.1.0 https://github.com/hdclans/relais.git /opt/relais
sudo cp /opt/relais/deploy/relais.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now relais
```

L'interface est ensuite accessible à l'adresse `http://<ip-du-serveur>:789` depuis tout poste du réseau. À la première visite, une vérification automatique d'environ une seconde précède l'ouverture de l'application.

Si le pare-feu `ufw` est actif, le port s'ouvre au réseau local (sous-réseau à adapter) :

```bash
sudo ufw allow from 192.168.1.0/24 to any port 789 proto tcp
```

**Mise à jour**, vers une version publiée dans le [journal des versions](CHANGELOG.md) :

```bash
sudo git -C /opt/relais fetch --tags
sudo git -C /opt/relais checkout v1.1.0
sudo systemctl restart relais
```

**Avec Docker**, à la place du service :

```bash
git clone --branch v1.1.0 https://github.com/hdclans/relais.git && cd relais
docker compose up -d
```

Les réglages vont dans un fichier `.env` à côté de `compose.yaml`, par exemple `RELAIS_LANG=en` ou `RELAIS_HOSTS=relais,relais.lan` : dans le conteneur, le nom de la machine n'est pas celui du serveur, donc les noms tapés dans la barre d'adresse sont à déclarer (les adresses IP marchent toujours). Les données restent dans le volume `relais-data`. Mise à jour : `git checkout <version>` puis `docker compose up -d --build`.

Relais filtre et protège par adresse de poste. Docker classique la transmet ; en mode *rootless* ou avec Podman sans privilèges, tous les postes arrivent sous une même adresse et le bouclier les traiterait ensemble : y préférer le service systemd.

**Essai rapide**, sans installation :

```bash
git clone https://github.com/hdclans/teampaste.git && cd teampaste
TEAMPASTE_PORT=8080 python3 -m teampaste
```

## Configuration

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
| `TEAMPASTE_LANG` | `auto` | Langue de l'interface : `auto` (celle du navigateur, avec un bouton pour en changer ; français s'il ne demande ni l'un ni l'autre), `fr` ou `en` (celle-là seulement). En 1.1.0 : `fr` (défaut) ou `en` |
| `TEAMPASTE_TLS_CERT` | | Certificat PEM : active le HTTPS ([mise en place](SECURITY.md#https)) |
| `TEAMPASTE_TLS_KEY` | | Clé privée PEM, si elle n'est pas dans le certificat |
| `TEAMPASTE_TOKEN` | | Jeton facultatif pour les scripts, 16 caractères au moins ([usage](#en-ligne-de-commande)) |
| `TEAMPASTE_AUTH` | `none` | [Connexion](#connexion) : `none`, `password` ou `oidc` |

Avec le service, les réglages s'ajoutent par `sudo systemctl edit teampaste`, puis `sudo systemctl restart teampaste` :

```ini
[Service]
Environment=TEAMPASTE_ALLOW=127.0.0.0/8,192.168.1.0/24
```

## Connexion

Par défaut, aucun compte n'est nécessaire. Pour choisir qui entre, régler `TEAMPASTE_AUTH` :

| `TEAMPASTE_AUTH` | Qui entre |
|---|---|
| `none` (défaut) | tout navigateur d'un réseau autorisé |
| `password` | qui connaît le mot de passe commun |
| `oidc` | les comptes de l'entreprise : Microsoft Entra ID, Google, Keycloak ou tout fournisseur OpenID Connect |

`password` et `oidc` exigent le HTTPS. Réglages et mise en place, pas à pas : [guide de connexion](docs/sign-in.fr.md).

## En ligne de commande

Pour un script ou un poste sans navigateur (PC fraîchement installé, serveur), TeamPaste accepte un jeton à la place de la vérification du navigateur et de la connexion. Il est facultatif : sans lui, rien ne change. Le générer une fois, par exemple avec `openssl rand -hex 16`, puis l'ajouter par `sudo systemctl edit teampaste` :

```ini
[Service]
Environment=TEAMPASTE_TOKEN=<jeton>
```

PowerShell :

```powershell
$h = @{ Authorization = "Bearer <jeton>" }
irm http://teampaste:789/raw -Headers $h                                   # dernière commande
irm http://teampaste:789/clip -Method Post -Headers $h -Body "Get-Disk" -ContentType "text/plain; charset=utf-8"
irm "http://teampaste:789/up?name=rapport.txt" -Method Post -Headers $h -InFile .\rapport.txt
irm http://teampaste:789/f/rapport.txt -Headers $h -OutFile rapport.txt
```

curl :

```bash
curl -H "Authorization: Bearer <jeton>" http://teampaste:789/raw
curl -H "Authorization: Bearer <jeton>" --data-binary @script.sh http://teampaste:789/clip
curl -H "Authorization: Bearer <jeton>" --data-binary @rapport.txt "http://teampaste:789/up?name=rapport.txt"
curl -H "Authorization: Bearer <jeton>" -O http://teampaste:789/f/rapport.txt
```

Le jeton donne le même accès que la page, depuis les réseaux autorisés seulement et dans tous les modes de connexion. Le garder hors des scripts partagés ; pour le changer, modifier la variable puis `sudo systemctl restart teampaste`. Sans HTTPS, il circule en clair.

## Sécurité

Accès limité au réseau local, protégé contre les robots de passage et les abus, avec une [connexion](#connexion) facultative. Sans HTTPS, ne pas y partager de mots de passe. Conseils de déploiement (VLAN, pare-feu, HTTPS) et détail des protections : [SECURITY.md](SECURITY.md).

## Stack

<p>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB" alt="React">
  <img src="https://img.shields.io/badge/three.js-r134-000000?logo=threedotjs&logoColor=white" alt="three.js">
  <img src="https://img.shields.io/badge/Vanta.js-RINGS-bb3b77" alt="Vanta.js">
  <img src="https://img.shields.io/badge/liquid--glass--react-1.1-3b3f46" alt="liquid-glass-react">
  <img src="https://img.shields.io/badge/esbuild-0.28-FFCF00?logo=esbuild&logoColor=black" alt="esbuild">
</p>

## Contribuer

Développement, tests et conventions : [CONTRIBUTING.md](CONTRIBUTING.md). Un bug ou une idée : [ouvrir une issue](https://github.com/hdclans/teampaste/issues/new/choose). À lire aussi : [code de conduite](CODE_OF_CONDUCT.md), [accessibilité](ACCESSIBILITY.md), [sécurité et données personnelles](SECURITY.md).

## Crédits

TeamPaste s'appuie sur les projets suivants :

- **Fond animé** : effet [RINGS](https://www.vantajs.com/?effect=rings) de [Vanta.js](https://github.com/tengbao/vanta) par [Teng Bao](https://github.com/tengbao), palette adaptée, sur [three.js](https://github.com/mrdoob/three.js) de [Ricardo Cabello (mrdoob)](https://github.com/mrdoob) et ses contributeurs
- **Panneaux en verre** : [liquid-glass-react](https://github.com/rdev/liquid-glass-react) par [Max Rovensky](https://github.com/rdev)
- **Interface** : [React](https://github.com/facebook/react) (Meta) et [esbuild](https://github.com/evanw/esbuild) par [Evan Wallace](https://github.com/evanw)
- **Polices** : [Inter](https://github.com/rsms/inter) par [Rasmus Andersson](https://github.com/rsms) et [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) par JetBrains
- **README** : mise en page inspirée de [dither-ts](https://github.com/lilianpichard/dither-ts) par [Lilian Pichard](https://github.com/lilianpichard)

Détail des licences : [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Licence

[MIT](LICENSE)
