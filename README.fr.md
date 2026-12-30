<div align="center">
  <img src="web/static/logo.svg" width="88" alt="TeamPaste">
  <h1>TeamPaste</h1>
  <p><strong>Le presse-papiers partagé de l'équipe, sur son propre réseau.</strong></p>
  <p>Coller un texte, une commande, une capture d'écran ou un fichier sur un PC, le copier sur un autre. Un navigateur suffit : rien à installer sur les postes.</p>
  <p>
    <img src="https://img.shields.io/badge/version-1.2.0--beta.1-bb3b77" alt="version 1.2.0-beta.1">
    <img src="https://img.shields.io/badge/python-3.9%2B-3b3f46" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/licence-MIT-3b3f46" alt="Licence MIT">
  </p>
  <p><strong>Français</strong>, <a href="README.md">English</a></p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshot.png">
    <source media="(max-width: 767px)" srcset="docs/demo-mobile.webp">
    <img src="docs/demo.webp" alt="Deux PC : une commande puis une image, envoyées sur l'un, copiée ou ouverte sur l'autre" width="860">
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

## Au quotidien

- **Une commande trouvée sur un PC, utile sur un autre.** On la colle, on appuie sur Entrée, on la copie de l'autre côté. Rien à retaper, pas de faute de frappe.
- **Une capture d'écran pour un collègue.** Ctrl+V sur la page : elle apparaît sur tous les écrans, avec un aperçu.
- **Un PC tout juste installé, sans compte ni messagerie.** On ouvre la page et on récupère le script ou le pilote.
- **L'information que tout le monde demande.** Elle reste sur la page une semaine, puis s'efface toute seule.
- **Une suppression trop rapide.** Elle attend 10 minutes dans la corbeille.

<p align="center">
  <img src="docs/screenshot.png" alt="Interface de TeamPaste" height="380">
  <img src="docs/screenshot-mobile.png" alt="TeamPaste sur mobile" height="380">
</p>

## Essayer

Avec Python 3.9 ou plus récent :

```bash
git clone https://github.com/hdclans/teampaste.git && cd teampaste
TEAMPASTE_PORT=8080 python3 -m teampaste
```

Puis ouvrir `http://localhost:8080`.

## Installation

Sur un serveur Linux, en service :

```bash
sudo git clone https://github.com/hdclans/teampaste.git /opt/teampaste
sudo cp /opt/teampaste/deploy/teampaste.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now teampaste
```

Ou avec Docker : `docker compose up -d` dans le dossier cloné.

TeamPaste est ensuite à l'adresse `http://<ip-du-serveur>:789` pour tous les postes du réseau. Sans [HTTPS](SECURITY.md#https), ne pas y partager de mots de passe.

Rien à cloner avec la bêta de la 1.2.0 : `teampaste.exe` pour Windows et `teampaste.pyz` pour tout ordinateur avec Python sont sur la page [Releases](https://github.com/hdclans/teampaste/releases). Lancer le fichier, il affiche l'adresse à ouvrir.

## Connexion

Par défaut, aucun compte n'est nécessaire. Pour choisir qui entre, régler `TEAMPASTE_AUTH` :

| `TEAMPASTE_AUTH` | Qui entre |
|---|---|
| `none` (défaut) | tout navigateur d'un réseau autorisé |
| `password` | qui connaît le mot de passe commun |
| `oidc` | les comptes de l'entreprise : Microsoft Entra ID, Google, Keycloak ou tout fournisseur OpenID Connect |

`password` et `oidc` exigent le HTTPS. Réglages et mise en place, pas à pas : [guide de connexion](docs/sign-in.fr.md).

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

## Documentation

- [Installation et réglages](docs/installation.fr.md) : pare-feu, mises à jour, Docker, tous les réglages
- [Connexion](docs/sign-in.fr.md) : mot de passe commun, Microsoft Entra ID, Google, Keycloak
- [En ligne de commande](docs/command-line.fr.md) : envoyer et récupérer depuis PowerShell ou curl
- [Sécurité](SECURITY.md) (en anglais) : protections, HTTPS, données personnelles
- [Journal des versions](CHANGELOG.md) (en anglais)

## Contribuer

Un bug ou une idée : [ouvrir une issue](https://github.com/hdclans/teampaste/issues/new/choose). Pour modifier le code : [CONTRIBUTING.md](CONTRIBUTING.md). À lire aussi : [code de conduite](CODE_OF_CONDUCT.md), [accessibilité](ACCESSIBILITY.md).

## Construit avec

<p>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB" alt="React">
  <img src="https://img.shields.io/badge/three.js-r134-000000?logo=threedotjs&logoColor=white" alt="three.js">
  <img src="https://img.shields.io/badge/Vanta.js-RINGS-bb3b77" alt="Vanta.js">
  <img src="https://img.shields.io/badge/liquid--glass--react-1.1-3b3f46" alt="liquid-glass-react">
  <img src="https://img.shields.io/badge/esbuild-0.28-FFCF00?logo=esbuild&logoColor=black" alt="esbuild">
</p>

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
