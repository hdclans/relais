# Connexion

**Français**, [English](sign-in.md)

Par défaut, aucun compte n'est nécessaire : tout navigateur d'un réseau autorisé entre. `RELAIS_AUTH` permet d'en demander plus, sur tous les postes à la fois :

| `RELAIS_AUTH` | Qui entre | Identité dans le journal |
|---|---|---|
| `none` (défaut) | tout navigateur d'un réseau autorisé | adresse |
| `password` | qui connaît le mot de passe commun | adresse |
| `oidc` | les comptes de l'entreprise : Microsoft Entra ID, Google, Keycloak ou tout fournisseur OpenID Connect | adresse et compte |

Quel que soit le mode, l'espace reste commun à tous ceux qui entrent, les contrôles du réseau et du navigateur passent en premier, et `RELAIS_TOKEN` marche toujours pour les scripts. Une session se termine au bout de `RELAIS_SESSION` heures ou par l'icône de déconnexion, en haut à droite de la page. Changer le mot de passe, le fournisseur ou la liste des autorisés déconnecte tout le monde. Un réglage manquant ou contradictoire empêche le démarrage ; la raison est dans le journal (`journalctl -u relais`).

Les deux modes exigent le HTTPS : Relais refuse de démarrer sans certificat, car les mots de passe et les sessions pourraient être lus sur le réseau. [L'activer](../SECURITY.md#https) d'abord.

## Réglages

| Variable | Défaut | Rôle |
|---|---|---|
| `RELAIS_AUTH` | `none` | Mode : `none`, `password` ou `oidc` |
| `RELAIS_SESSION` | `720`, ou `12` avec `oidc` | Délai avant de devoir se reconnecter, en heures |
| `RELAIS_PASSWORD` | | Mot de passe commun, 10 caractères au moins, pour `password` |
| `RELAIS_URL` | | Adresse tapée dans les navigateurs, comme `https://relais.example.lan:789` ; pour `oidc` seulement, qui l'exige comme les trois suivantes |
| `RELAIS_OIDC_ISSUER` | | Adresse de l'émetteur (*issuer*) chez le fournisseur |
| `RELAIS_OIDC_CLIENT_ID` | | Identifiant de Relais chez le fournisseur |
| `RELAIS_OIDC_CLIENT_SECRET` | | Son secret |
| `RELAIS_OIDC_ALLOW` | | Adresses (`ana@example.com`) et domaines (`@example.com`) autorisés |
| `RELAIS_OIDC_GROUPS` | | Groupes ou rôles autorisés |

`RELAIS_PASSWORD_FILE` et `RELAIS_OIDC_CLIENT_SECRET_FILE` désignent un fichier qui contient la valeur. Une variable de connexion vide compte comme absente.

## Mot de passe commun

10 caractères au moins.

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

**Avec Docker**, créer le même fichier et le donner, avec le certificat et sa clé, à l'utilisateur du conteneur (`sudo chown 10001 /etc/relais/password /etc/relais/relais.crt /etc/relais/relais.key`), puis créer `compose.override.yaml` à côté de `compose.yaml`. `docker compose up -d` lit les deux :

```yaml
services:
  relais:
    environment:
      RELAIS_AUTH: password
      RELAIS_PASSWORD_FILE: /run/secrets/relais_password
      RELAIS_TLS_CERT: /run/secrets/relais_crt
      RELAIS_TLS_KEY: /run/secrets/relais_key
    secrets: [relais_password, relais_crt, relais_key]
secrets:
  relais_password:
    file: /etc/relais/password
  relais_crt:
    file: /etc/relais/relais.crt
  relais_key:
    file: /etc/relais/relais.key
```

Plus court mais moins protégé pour le mot de passe : `RELAIS_AUTH=password` et `RELAIS_PASSWORD='<mot de passe>'` dans `.env`, guillemets simples compris, car Compose remplace les `$` en dehors. `docker inspect` montre alors le mot de passe.

## Microsoft Entra ID

Deux conditions : un [certificat](../SECURITY.md#https) pour le nom tapé dans les navigateurs, et un serveur et des postes qui joignent `login.microsoftonline.com`. Dans le [centre d'administration Microsoft Entra](https://entra.microsoft.com) (menus donnés en anglais) :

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

### Qui entre

Sans l'un de ces choix, tous les comptes du tenant entrent, invités compris :

- **Affectation**, sans rien régler dans Relais : **Enterprise apps** > l'application > **Properties** > **Assignment required?** sur **Yes**, puis choisir les personnes dans **Users and groups**. Elles ne peuvent plus donner leur accord elles-mêmes : le donner une fois pour toutes par **Permissions > Grant admin consent**. Affecter un groupe demande une licence Entra ID P1 ou P2 et laisse de côté les groupes imbriqués.
- **Un rôle d'application** : **App registrations** > l'application > **App roles > Create app role**, pour **Users/Groups**, avec une valeur comme `Relais.User`. L'attribuer dans **Enterprise apps** > l'application > **Users and groups**, puis régler `RELAIS_OIDC_GROUPS=Relais.User`.
- **Des groupes** : **Token configuration > Add groups claim**, puis `RELAIS_OIDC_GROUPS` avec leurs identifiants d'objet, séparés par des virgules. Préférer **Groups assigned to the application** : au-delà de 200 groupes, Entra ID n'en transmet plus aucun et Relais refuse le compte.
- **Des adresses** : `RELAIS_OIDC_ALLOW=ana@example.com,@partenaire.example` compare le nom de connexion (`preferred_username`). Microsoft déconseille d'accorder un accès sur cette valeur, qui peut changer : à garder pour une petite équipe.

Avec `RELAIS_OIDC_GROUPS` et `RELAIS_OIDC_ALLOW` ensemble, remplir l'une des deux conditions suffit.

## Google, Keycloak et les autres

Les variables sont les mêmes. Chez le fournisseur, créer un client web avec un secret et l'adresse de retour `<RELAIS_URL>/auth/callback`. `RELAIS_OIDC_ISSUER` est la valeur `issuer` de sa page `/.well-known/openid-configuration`, à la lettre près.

Sans `RELAIS_OIDC_ALLOW` ni `RELAIS_OIDC_GROUPS`, tous les comptes du fournisseur entrent, et une ligne du journal le dit au démarrage. Google fait exception : Relais ne démarre pas sans `RELAIS_OIDC_ALLOW`.

- **Google** : émetteur `https://accounts.google.com`, client créé sur la page [Clients](https://console.developers.google.com/auth/clients). `RELAIS_OIDC_ALLOW` est obligatoire, car Google connecte n'importe quel compte Google. Il accepte les comptes Google Workspace et les adresses `gmail.com`, pas un compte personnel ouvert avec une adresse d'entreprise. Google n'accepte qu'une adresse de retour sous un domaine public : `relais.example.com`, pas `relais.example.lan`.
- **Keycloak** : émetteur `https://<serveur>/realms/<realm>`, client avec **Client authentication** activé. `RELAIS_OIDC_GROUPS` demande un mapper qui ajoute une valeur `groups` au jeton d'identité.
- **Autres** (Authentik, Okta...) : `RELAIS_OIDC_ALLOW` ne se fie qu'à une adresse que le fournisseur déclare vérifiée (`email_verified`) ; `RELAIS_OIDC_GROUPS` lit les valeurs `groups` et `roles`.

Un site sans Internet a besoin d'un fournisseur sur son propre réseau. Si une autorité interne a signé le certificat du fournisseur, ajouter `Environment=SSL_CERT_FILE=/etc/relais/ca.crt`.
