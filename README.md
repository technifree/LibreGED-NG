# LibreGED NG 1.0.1

**Vos documents, chez vous.**

Gestion électronique de documents libre, pour un ordinateur personnel ou un réseau privé. Classez, recherchez, prévisualisez et partagez vos documents sans abonnement ni cloud obligatoire.

[English](README_EN.md) · [Téléchargements GitHub](https://github.com/technifree/LibreGED-NG/releases/tag/v1.0.1) · [Signaler un problème](https://github.com/technifree/LibreGED-NG/issues)

## Télécharger

| Système | Édition | Fichier à choisir |
|---|---|---|
| Windows x64 | Installation | `*-windows-x64-setup.exe` |
| Windows x64 | Portable | `*-windows-x64-portable.zip` |
| Windows x64 | Serveur | `*-windows-x64-server.zip` |
| Linux x86_64 | Installation / serveur | `libreged-ng_1.0.1_amd64.deb` |
| Linux x86_64 | Sans installation | `*-x86_64.AppImage` |
| Linux x86_64 | Portable | `*-linux-x86_64-portable.tar.gz` |
| macOS Intel | Installation | `*-macos-x86_64.dmg` |
| macOS Intel | Portable | `*-macos-x86_64-portable.zip` |

**Disponibilité :** seuls les fichiers présents sur la [page de la release](https://github.com/technifree/LibreGED-NG/releases/tag/v1.0.1) sont téléchargeables. Les fichiers Linux ont passé la CI et le démarrage portable a été validé sous LMDE ; leur publication est conditionnée aux vérifications de redistribution. Apple Silicon natif est reporté, Rosetta non validé. Les Mac Intel disposent de paquets non notarisés, avec recette physique encore incomplète.

## Choisir son mode

- **Autonome :** installez ou ouvrez le programme, choisissez un dossier documentaire, utilisez LibreGED hors Internet.
- **Portable :** extrayez l'archive entière et conservez programme, marqueur et données ensemble.
- **Réseau privé :** un moteur sur le serveur, accès depuis le navigateur des utilisateurs via HTTPS. Les documents peuvent être sur un NAS, la base SQLite reste locale au serveur.

## Documentation

| Guide | Français | English |
|---|---|---|
| Installation | [Lire](INSTALLATION.md) | [Read](INSTALLATION_EN.md) |
| Utilisation | [Lire](GUIDE_UTILISATEUR.md) | [Read](USER_GUIDE.md) |
| Administration et serveur | [Lire](ADMINISTRATION.md) | [Read](ADMINISTRATION_EN.md) |

Références complémentaires (certaines sections sont historiques) : [Companion](GUIDE_COMPANION.md), [Sauvegardes](GUIDE_SAUVEGARDE.md), [Réseau](GUIDE_RESEAU.md), [Sécurité](SECURITY.md), [Construction depuis les sources](BUILD_FROM_SOURCE.md), [Notices tierces](THIRD_PARTY_NOTICES.md).

## À savoir

Aucun Python à installer pour les paquets autonomes ; Companion distant possède ses propres prérequis. Windows requiert le runtime Visual C++ x64. Ne publiez pas le serveur directement sur Internet. HTTPS exige un certificat de confiance fourni par l'administrateur. Après redémarrage, les sauvegardes chiffrées planifiées doivent être déverrouillées. Testez la restauration avant toute migration de production. Les services Windows et macOS disposent de validations CI, sans recette physique complète.

Code sous [licence MIT](LICENSE). Les composants tiers conservent leurs licences respectives ; consulter les notices et les éléments de redistribution accompagnant les binaires concernés. Pas de garantie de support ni de certification de sécurité.
