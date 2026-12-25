<div align="center">
  <img src="web/static/logo.svg" width="88" alt="Relais">
  <h1>Relais</h1>
  <p><strong>Partage instantané de commandes et de fichiers sur le réseau interne.</strong></p>
  <p>Python seul, sans dépendance, sans compte à créer ni télémétrie : rien n'est chargé depuis Internet.</p>
  <p>
    <img src="https://img.shields.io/badge/version-1.1.0-bb3b77" alt="version 1.1.0">
    <img src="https://img.shields.io/badge/python-3.9%2B-3b3f46" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/licence-MIT-3b3f46" alt="Licence MIT">
  </p>
  <p><strong>Français</strong>, <a href="README.md">English</a></p>
  <picture>
    <source media="(max-width: 767px)" srcset="docs/demo-mobile.avif">
    <img src="docs/demo.avif" alt="Démonstration : une commande est saisie, envoyée et copiée, un fichier est déposé, les colonnes sont inversées, puis une commande supprimée est restaurée depuis l'Historique" width="860">
  </picture>
</div>

## Pourquoi Relais

- Texte et fichiers partagés instantanément
- Communication en direct entre les postes
- Commun à tous, sans compte à créer
- Connexion à la demande : mot de passe commun ou comptes de l'entreprise
- Fonctionne même sans Internet
- Fichiers déposés par glisser-déposer ou Ctrl+V
- Suppressions annulables pendant 10 minutes
- Installé en quelques commandes

<p align="center">
  <img src="docs/screenshot.png" alt="Interface de Relais" height="380">
  <img src="docs/screenshot-mobile.png" alt="Relais sur mobile" height="380">
</p>

## Installation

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
git clone https://github.com/hdclans/relais.git && cd relais
RELAIS_PORT=8080 python3 -m relais
```

## Configuration

| Variable | Défaut | Rôle |
|---|---|---|
| `RELAIS_PORT` | `789` | Port d'écoute |
| `RELAIS_HOST` | `0.0.0.0` | Adresse d'écoute |
| `RELAIS_DIR` | `./data` (`/var/lib/relais` avec le service) | Dossier des commandes et fichiers |
| `RELAIS_MAX_UPLOAD` | `200` | Taille maximale d'un fichier, en Mo |
| `RELAIS_MAX_STORAGE` | `2048` | Espace total des fichiers, en Mo |
| `RELAIS_TTL` | `168` | Délai avant effacement automatique, en heures (`0` = jamais) |
| `RELAIS_ALLOW` | `private` | Réseaux autorisés : `private` (réseaux locaux et VPN), liste CIDR ou `any` |
| `RELAIS_HOSTS` | | Noms d'hôte supplémentaires (adresses IP et nom de la machine déjà acceptés) |
| `RELAIS_LANG` | `fr` | Langue de l'interface : `fr` ou `en` |
| `RELAIS_TLS_CERT` | | Certificat PEM : active le HTTPS ([mise en place](SECURITY.md#https)) |
| `RELAIS_TLS_KEY` | | Clé privée PEM, si elle n'est pas dans le certificat |
| `RELAIS_TOKEN` | | Jeton facultatif pour les scripts, 16 caractères au moins ([usage](#en-ligne-de-commande)) |
| `RELAIS_AUTH` | `none` | [Connexion](#connexion) : `none`, `password` ou `oidc` |
| `RELAIS_SESSION` | `720`, ou `12` avec `oidc` | Délai avant de devoir se reconnecter, en heures |
| `RELAIS_PASSWORD` | | Mot de passe commun, 10 caractères au moins, pour `password` |
| `RELAIS_URL` | | Adresse tapée dans les navigateurs, comme `https://relais.example.lan:789` ; pour `oidc` seulement, qui l'exige comme les trois suivantes |
| `RELAIS_OIDC_ISSUER` | | Adresse de l'émetteur (*issuer*) chez le fournisseur |
| `RELAIS_OIDC_CLIENT_ID` | | Identifiant de Relais chez le fournisseur |
| `RELAIS_OIDC_CLIENT_SECRET` | | Son secret |
| `RELAIS_OIDC_ALLOW` | | Adresses (`ana@example.com`) et domaines (`@example.com`) autorisés |
| `RELAIS_OIDC_GROUPS` | | Groupes ou rôles autorisés |

`RELAIS_PASSWORD_FILE` et `RELAIS_OIDC_CLIENT_SECRET_FILE` désignent un fichier qui contient la valeur. Une variable de connexion vide compte comme absente.

Avec le service, les réglages s'ajoutent par `sudo systemctl edit relais`, puis `sudo systemctl restart relais` :

```ini
[Service]
Environment=RELAIS_ALLOW=127.0.0.0/8,192.168.1.0/24
```

## Connexion

Par défaut, aucun compte n'est nécessaire : tout navigateur d'un réseau autorisé entre. `RELAIS_AUTH` permet d'en demander plus, sur tous les postes à la fois :

| `RELAIS_AUTH` | Qui entre | Identité dans le journal |
|---|---|---|
| `none` (défaut) | tout navigateur d'un réseau autorisé | adresse |
| `password` | qui connaît le mot de passe commun | adresse |
| `oidc` | les comptes de l'entreprise : Microsoft Entra ID, Google, Keycloak ou tout fournisseur OpenID Connect | adresse et compte |

Quel que soit le mode, l'espace reste commun à tous ceux qui entrent, les contrôles du réseau et du navigateur passent en premier, et `RELAIS_TOKEN` marche toujours pour les scripts. Une session se termine au bout de `RELAIS_SESSION` heures ou par l'icône de déconnexion, en haut à gauche de la page. Changer le mot de passe, le fournisseur ou la liste des autorisés déconnecte tout le monde. Un réglage manquant ou contradictoire empêche le démarrage ; la raison est dans le journal (`journalctl -u relais`).

### Mot de passe commun

10 caractères au moins. Sans HTTPS, il circule en clair : [activer le HTTPS](SECURITY.md#https) d'abord.

**Avec le service**, l'écrire dans un fichier que seul root peut lire :

```bash
sudo install -D -m 600 /dev/null /etc/relais/password
sudoedit /etc/relais/password
```

Puis `sudo systemctl edit relais`, suivi de `sudo systemctl restart relais` :

```ini
[Service]
LoadCredential=password:/etc/relais/password
Environment=RELAIS_AUTH=password RELAIS_PASSWORD_FILE=%d/password
```

`RELAIS_PASSWORD` marche aussi, mais `systemctl show relais` montre le contenu de `Environment=` à tout utilisateur du serveur.

**Avec Docker**, créer le même fichier et le donner à l'utilisateur du conteneur (`sudo chown 10001 /etc/relais/password`), puis créer `compose.override.yaml` à côté de `compose.yaml`. `docker compose up -d` lit les deux :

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

Plus court mais moins protégé : `RELAIS_AUTH=password` et `RELAIS_PASSWORD='<mot de passe>'` dans `.env`, guillemets simples compris, car Compose remplace les `$` en dehors. `docker inspect` montre alors le mot de passe.

### Microsoft Entra ID

Deux conditions : le [HTTPS](SECURITY.md#https) sous le nom tapé dans les navigateurs, et un serveur et des postes qui joignent `login.microsoftonline.com`. Dans le [centre d'administration Microsoft Entra](https://entra.microsoft.com) (menus donnés en anglais) :

1. **Entra ID > App registrations > New registration** : un nom, le type de compte **Single tenant only**, puis **Register**. La page d'ensemble montre l'identifiant de l'application (client) et celui de l'annuaire (tenant).
2. **Authentication > Add Redirect URI > Web** : `https://relais.example.lan:789/auth/callback`. C'est `RELAIS_URL` suivi de `/auth/callback`, port compris.
3. **Certificates & secrets > Client secrets > New client secret** : copier la valeur tout de suite, elle n'est affichée qu'une fois. Un secret dure 24 mois au plus : noter sa date de fin, car passé ce jour plus personne ne se connecte tant qu'un nouveau n'est pas en place.
4. Décider [qui entre](#qui-entre).

Écrire le secret dans `/etc/relais/oidc-secret`, comme le mot de passe plus haut, puis `sudo systemctl edit relais`, suivi de `sudo systemctl restart relais` :

```ini
[Service]
LoadCredential=oidc-secret:/etc/relais/oidc-secret
Environment=RELAIS_AUTH=oidc RELAIS_URL=https://relais.example.lan:789
Environment=RELAIS_OIDC_ISSUER=https://login.microsoftonline.com/<id du tenant>/v2.0
Environment=RELAIS_OIDC_CLIENT_ID=<id du client>
Environment=RELAIS_OIDC_CLIENT_SECRET_FILE=%d/oidc-secret
```

Avec Docker, le secret du client, le certificat et sa clé passent par `secrets:` comme le mot de passe, avec `RELAIS_OIDC_CLIENT_SECRET_FILE`, `RELAIS_TLS_CERT` et `RELAIS_TLS_KEY` réglés sur leur chemin dans `/run/secrets/`.

#### Qui entre

Sans l'un de ces choix, tous les comptes du tenant entrent, invités compris :

- **Affectation**, sans rien régler dans Relais : **Enterprise apps** > l'application > **Properties** > **Assignment required?** sur **Yes**, puis choisir les personnes dans **Users and groups**. Elles ne peuvent plus donner leur accord elles-mêmes : le donner une fois pour toutes par **Permissions > Grant admin consent**. Affecter un groupe demande une licence Entra ID P1 ou P2 et laisse de côté les groupes imbriqués.
- **Un rôle d'application** : **App registrations** > l'application > **App roles > Create app role**, pour **Users/Groups**, avec une valeur comme `Relais.User`. L'attribuer dans **Enterprise apps** > l'application > **Users and groups**, puis régler `RELAIS_OIDC_GROUPS=Relais.User`.
- **Des groupes** : **Token configuration > Add groups claim**, puis `RELAIS_OIDC_GROUPS` avec leurs identifiants d'objet, séparés par des virgules. Préférer **Groups assigned to the application** : au-delà de 200 groupes, Entra ID n'en transmet plus aucun et Relais refuse le compte.
- **Des adresses** : `RELAIS_OIDC_ALLOW=ana@example.com,@partenaire.example` compare le nom de connexion (`preferred_username`). Microsoft déconseille d'accorder un accès sur cette valeur, qui peut changer : à garder pour une petite équipe.

Avec `RELAIS_OIDC_GROUPS` et `RELAIS_OIDC_ALLOW` ensemble, remplir l'une des deux conditions suffit.

### Google, Keycloak et les autres

Les variables sont les mêmes. Chez le fournisseur, créer un client web avec un secret et l'adresse de retour `<RELAIS_URL>/auth/callback`. `RELAIS_OIDC_ISSUER` est la valeur `issuer` de sa page `/.well-known/openid-configuration`, à la lettre près.

Sans `RELAIS_OIDC_ALLOW` ni `RELAIS_OIDC_GROUPS`, tous les comptes du fournisseur entrent, et une ligne du journal le dit au démarrage. Google fait exception : Relais ne démarre pas sans `RELAIS_OIDC_ALLOW`.

- **Google** : émetteur `https://accounts.google.com`, client créé sur la page [Clients](https://console.developers.google.com/auth/clients). `RELAIS_OIDC_ALLOW` est obligatoire, car Google connecte n'importe quel compte Google. Il accepte les comptes Google Workspace et les adresses `gmail.com`, pas un compte personnel ouvert avec une adresse d'entreprise. Google n'accepte qu'une adresse de retour sous un domaine public : `relais.example.com`, pas `relais.example.lan`.
- **Keycloak** : émetteur `https://<serveur>/realms/<realm>`, client avec **Client authentication** activé. `RELAIS_OIDC_GROUPS` demande un mapper qui ajoute une valeur `groups` au jeton d'identité.
- **Autres** (Authentik, Okta...) : `RELAIS_OIDC_ALLOW` ne se fie qu'à une adresse que le fournisseur déclare vérifiée (`email_verified`) ; `RELAIS_OIDC_GROUPS` lit les valeurs `groups` et `roles`.

Un site sans Internet a besoin d'un fournisseur sur son propre réseau. Si une autorité interne a signé le certificat du fournisseur, ajouter `Environment=SSL_CERT_FILE=/etc/relais/ca.crt`.

## En ligne de commande

Pour un script ou un poste sans navigateur (PC fraîchement installé, serveur), Relais accepte un jeton à la place de la vérification du navigateur et de la connexion. Il est facultatif : sans lui, rien ne change. Le générer une fois, par exemple avec `openssl rand -hex 16`, puis l'ajouter par `sudo systemctl edit relais` :

```ini
[Service]
Environment=RELAIS_TOKEN=<jeton>
```

PowerShell :

```powershell
$h = @{ Authorization = "Bearer <jeton>" }
irm http://relais:789/raw -Headers $h                                   # dernière commande
irm http://relais:789/clip -Method Post -Headers $h -Body "Get-Disk" -ContentType "text/plain; charset=utf-8"
irm "http://relais:789/up?name=rapport.txt" -Method Post -Headers $h -InFile .\rapport.txt
irm http://relais:789/f/rapport.txt -Headers $h -OutFile rapport.txt
```

curl :

```bash
curl -H "Authorization: Bearer <jeton>" http://relais:789/raw
curl -H "Authorization: Bearer <jeton>" --data-binary @script.sh http://relais:789/clip
curl -H "Authorization: Bearer <jeton>" --data-binary @rapport.txt "http://relais:789/up?name=rapport.txt"
curl -H "Authorization: Bearer <jeton>" -O http://relais:789/f/rapport.txt
```

Le jeton donne le même accès que la page, depuis les réseaux autorisés seulement et dans tous les modes de connexion. Le garder hors des scripts partagés ; pour le changer, modifier la variable puis `sudo systemctl restart relais`. Sans HTTPS, il circule en clair.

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

Développement, tests et conventions : [CONTRIBUTING.md](CONTRIBUTING.md).

## Crédits

Relais s'appuie sur les projets suivants :

- **Fond animé** : effet [RINGS](https://www.vantajs.com/?effect=rings) de [Vanta.js](https://github.com/tengbao/vanta) par [Teng Bao](https://github.com/tengbao), palette adaptée, sur [three.js](https://github.com/mrdoob/three.js) de [Ricardo Cabello (mrdoob)](https://github.com/mrdoob) et ses contributeurs
- **Panneaux en verre** : [liquid-glass-react](https://github.com/rdev/liquid-glass-react) par [Max Rovensky](https://github.com/rdev)
- **Interface** : [React](https://github.com/facebook/react) (Meta) et [esbuild](https://github.com/evanw/esbuild) par [Evan Wallace](https://github.com/evanw)
- **Polices** : [Inter](https://github.com/rsms/inter) par [Rasmus Andersson](https://github.com/rsms) et [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) par JetBrains
- **README** : mise en page inspirée de [dither-ts](https://github.com/lilianpichard/dither-ts) par [Lilian Pichard](https://github.com/lilianpichard)

Détail des licences : [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Licence

[MIT](LICENSE)
