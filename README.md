# LibreGED NG 1.0.0-rc1

Gestion documentaire locale et réseau, sans service cloud obligatoire. Release candidate de test, non stable. [English](README_EN.md)

## Choisir son édition

| Édition | Linux x86_64 | Windows x64 | macOS Intel / Apple Silicon |
|---|---|---|---|
| Desktop | DEB ou AppImage | EXE | DMG |
| Portable | tar.gz (AppImage et profil) | ZIP | ZIP |
| Server | DEB et systemd | ZIP Server et SCM | APP installée et launchd |

Desktop : installer, ouvrir LibreGED NG, choisir le mode autonome puis le dossier documentaire. Le profil reste sur le poste. Portable : extraire l'archive entière dans un dossier accessible en écriture et conserver ensemble le programme, le marqueur et les données. Server : suivre le guide administrateur, en console ou via le formulaire de configuration graphique (installation du service séparée). Ne pas utiliser un exécutable portable comme service système.

## Guides

- [Guide utilisateur](GUIDE_UTILISATEUR.md) / [English](USER_GUIDE.md)
- [Installation Server](SERVER.md) / [English](SERVER_EN.md)
- [Portable](PORTABLE.md), [Windows](WINDOWS.md), [macOS](MACOS.md), [construction des distributions](DISTRIBUTION.md)
- [Companion](GUIDE_COMPANION.md), [sauvegarde et restauration](GUIDE_SAUVEGARDE.md) / [English](GUIDE_SAUVEGARDE_EN.md)
- [Sécurité](SECURITY.md), [recette avant publication](RELEASE_CHECKLIST.md), [notes RC1](RELEASE_1.0.0-rc1.md)

## Limites de la RC

Linux Desktop et service systemd ont été testés sur les révisions précédentes. Windows Desktop a également été essayé ; les services Windows/macOS et les distributions macOS disposent de validations CI antérieures, pas de recette physique complète. Les applications macOS ne sont pas notarisées. Les certificats HTTPS doivent être fournis et approuvés par les clients. Les sauvegardes chiffrées planifiées exigent un déverrouillage après redémarrage. Le contrôle NAS pendant les opérations est spécifique à Linux et ne constitue pas un watchdog permanent. Ne pas exposer le serveur sur Internet. Ne pas remplacer une bibliothèque de production avec cette RC sans sauvegarde et essai de restauration.

Les workflows produisent des artefacts privés de recette, pas de publication automatique.

Licence du code LibreGED NG : [MIT](LICENSE) (SPDX: MIT). Les composants tiers restent soumis à leurs propres licences. Les notices et droits des ressources doivent être vérifiés avant diffusion publique.
