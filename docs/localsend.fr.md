# TeamPaste ou LocalSend ?

**Français**, [English](localsend.md)

[LocalSend](https://github.com/localsend/localsend) est un excellent outil, bien plus répandu, pour un autre besoin.

| | TeamPaste | LocalSend |
|---|---|---|
| Fait pour | Un espace que toute l'équipe consulte | Un envoi d'un appareil à un autre |
| Sur chaque appareil | Un navigateur | L'application LocalSend, ou sa page web pour un usage ponctuel |
| Serveur | Un, sous Linux ou Docker | Aucun |
| Pare-feu | Un port, sur le serveur | Port 53317 ouvert en entrée sur les appareils |
| Contenu | Reste disponible pour tous, 7 jours par défaut | Va à l'appareil qui le reçoit |
| Chiffrement | Une fois un [certificat](../SECURITY.md#https) en place | D'origine |

LocalSend convient aux appareils personnels, à un envoi vers une personne ou à un lieu sans serveur. TeamPaste convient aux PC d'entreprise où rien ne peut être installé, ou à un texte dont tout le monde a besoin.
