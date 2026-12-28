# LibreGED NG — préparation de publication

Cette révision est une **candidate de test**, pas une version 1.0. Le dépôt privé reste le support de compilation. Les workflows ne disposent que de permissions de lecture des sources, et téléversent des artefacts de test ; ils ne créent pas de release publique.

## Trois éditions, une seule base de code

| Édition | Windows x64 | Linux x86_64 | macOS Intel / Apple Silicon |
|---|---|---|---|
| Desktop | EXE | DEB / AppImage (profil utilisateur) | DMG / APP |
| Portable | ZIP | tar.gz (AppImage + profil local) | ZIP / APP |
| Server | Service Windows à intégrer | Unité systemd générable, recette réelle à faire | Service launchd à intégrer |

Le mode Server est prévu au jalon 0.8.0. L’accès Web depuis Windows/macOS à un serveur Linux n’implique pas que le service serveur soit validé nativement sur ces systèmes.

## Alpha4 : recette de référence (compilations CI réussies)

1. Créer une branche `dev-0.7.0-alpha4` depuis le commit alpha3 corrigé et validé.
2. Appliquer le correctif des sources, vérifier le diff puis pousser. Vérifier les quatre constructions natives (Linux, Windows, macOS Intel, macOS ARM64). Les workflows macOS et Linux ciblent la branche de développement, pour limiter les compilations privées inutiles.
3. Télécharger les artefacts et vérifier les SHA-256. Tester les paquets sur des postes propres, sans environnement Python. Ne pas utiliser une bibliothèque de production. Vérifier aussi mise à jour et désinstallation.
4. Tester les éditions Portable après un déplacement réel, puis sur un autre ordinateur de la même plateforme et avec changement de lettre de lecteur Windows. Vérifier les sauvegardes, métadonnées et coexistence avec le profil Desktop. Le test automatisé déplace un dossier sur le même système de fichiers, pas une clé USB entre deux machines.
5. macOS : valider la vraie ouverture Finder, les permissions, le Companion, les deux architectures et l’intégration graphique. Le candidat actuel a un contrôleur visible et le navigateur système. L'UX native n'est pas encore équivalente à celle de Linux/Windows.

## 0.8.0-alpha3

Voir `SERVER.md` : configuration HTTPS hors interface et unité systemd. La recette sur un serveur réel, les services Windows/macOS, l’assistant graphique et les sauvegardes chiffrées autonomes restent ouverts.

## Avant une publication grand public

- [ ] Valider les binaires et les trois modes d’exploitation, avec versions d'OS minimales documentées et supports portables testés. Ne pas annoncer les plateformes non testées comme prises en charge.
- [ ] Choisir/confirm­er la licence du logiciel et du Companion (reprendre la licence historique après vérification si applicable). Le dépôt de sources actuel ne contient pas de fichier LICENSE à la racine. Ne pas inventer une licence ni publier sous une licence non approuvée.
- [ ] Inventorier et intégrer les notices et obligations de toutes les dépendances embarquées (dont Python/Tcl/Tk, PyInstaller, cryptography, Pillow, pystray, Xlib, dbus-next, pywin32, psutil), vérifier les ressources et les droits de redistribution. Figer les versions et les outils de construction.
- [ ] Signer les distributions Windows et préparer la signature Developer ID / notarisation macOS. Aucun contournement de Gatekeeper ne fait partie de la procédure d'installation finale.
- [ ] Vérifier compatibilité glibc sur plusieurs distributions, Wayland et postes vierges. La CI Ubuntu 22.04 est une cible de construction, pas une garantie de compatibilité universelle.
- [ ] Finaliser le service Windows / launchd / systemd et l'assistant HTTPS/NAS (sans exposition Internet par défaut), les sauvegardes automatiques, la récupération après redémarrage et la recette multiutilisateur. Base SQLite sur stockage local, pas directement sur SMB/NFS.
- [ ] Documentation utilisateur / installation / administration FR et EN, politique de sécurité et canal de signalement.
- [ ] Préparer notes de version, sommes SHA-256, nomenclature des artefacts, revue du dépôt (aucun secret ou document personnel), publication et test des téléchargements.

Une préversion publique est envisageable après décision explicite et vérification des licences et des limites, en annonçant exactement les OS et éditions validés. Ne pas appeler cette préversion 1.0 stable. Conserver la production existante intacte.

## 0.8.0-alpha4

- [ ] Linux NAS disconnection/reconnection on a disposable mount; HTTP 503, index preserved, backup blocked, restart after verification.
- [ ] Confirm full CI on all four environments.
- [ ] Native Windows/macOS NAS validation, unattended encrypted backups and HTTPS provisioning remain open.
