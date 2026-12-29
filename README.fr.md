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

## Pourquoi TeamPaste

- Remplace l'e-mail, le message WhatsApp ou la clé USB pour passer un texte ou une image d'un PC à l'autre
- Un espace pour toute l'équipe, en direct sur chaque page ouverte, sans compte
- Un seul serveur à installer, en Python seul, qui marche sans Internet et n'envoie rien à l'extérieur
- Un mot de passe commun ou les comptes de l'entreprise, pour choisir qui entre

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

La prochaine version existera aussi en un seul fichier, avec un programme Windows, et en image Docker prête à l'emploi.

## Documentation

- [Installation et réglages](docs/installation.fr.md) : pare-feu, mises à jour, Docker, tous les réglages
- [Connexion](docs/sign-in.fr.md) : mot de passe commun, Microsoft Entra ID, Google, Keycloak
- [En ligne de commande](docs/command-line.fr.md) : envoyer et récupérer depuis PowerShell ou curl
- [Sécurité](SECURITY.md) (en anglais) : protections, HTTPS, données personnelles
- [TeamPaste ou LocalSend ?](docs/localsend.fr.md) : lequel pour quel besoin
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

Les auteurs de ces projets et leurs licences : [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Mise en page du README inspirée de [dither-ts](https://github.com/lilianpichard/dither-ts) par [Lilian Pichard](https://github.com/lilianpichard).

## Licence

[MIT](LICENSE)
