# LibreGED NG 1.0.1 — Installation

[English](INSTALLATION_EN.md) · [Accueil](README.md) · [Utilisation](GUIDE_UTILISATEUR.md) · [Administration](ADMINISTRATION.md)

LibreGED NG est une gestion électronique de documents personnelle ou partagée. Vos documents restent sur votre ordinateur ou votre stockage réseau. Aucun compte cloud ni abonnement n'est nécessaire.

## 1. Choisir le bon téléchargement

Ouvrez la [page de la version 1.0.1](https://github.com/technifree/LibreGED-NG/releases/tag/v1.0.1). Seuls les fichiers effectivement présents dans la section Assets sont disponibles. Les noms ci-dessous identifient les éditions prévues ; si un fichier manque, sa diffusion n'est pas encore ouverte.

| Système | Installation classique | Portable |
|---|---|---|
| Windows 10/11 x64 | `LibreGED-NG-1.0.1-windows-x64-setup.exe` | `LibreGED-NG-1.0.1-windows-x64-portable.zip` |
| Linux x86_64 | `libreged-ng_1.0.1_amd64.deb` ou `LibreGED-NG-1.0.1-x86_64.AppImage` | `LibreGED-NG-1.0.1-linux-x86_64-portable.tar.gz` |
| macOS Intel | `LibreGED-NG-1.0.1-macos-x86_64.dmg` | `LibreGED-NG-1.0.1-macos-x86_64-portable.zip` |

Apple Silicon (M1 et suivants) : édition native reportée ; compatibilité Rosetta non validée. Windows ARM et Linux ARM non proposés. Les versions minimales de macOS ne sont pas établies par une recette physique complète.

Pour héberger une bibliothèque partagée, utilisez le DEB Linux ou le ZIP `LibreGED-NG-1.0.1-windows-x64-server.zip`. Sur Mac Intel, le service launchd est une procédure technique à valider sur la machine cible. Voir le [guide administrateur](ADMINISTRATION.md). Ne choisissez pas les archives « Source code » pour une installation ordinaire.

## 2. Windows

1. Vérifiez dans Paramètres → Système → Informations système que Windows est x64.
2. Si nécessaire, installez le [redistribuable Microsoft Visual C++ v14 x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). Cette opération peut demander des droits administrateur.
3. Téléchargez puis ouvrez l'EXE. Suivez l'assistant d'installation par utilisateur.
4. Lancez LibreGED NG depuis le menu Démarrer. Le raccourci Récupération permet de dépanner une bibliothèque lorsque le moteur est arrêté.

Python n'est pas nécessaire. Si Windows bloque le fichier, vérifiez sa provenance et son empreinte ; ne désactivez pas les protections du système.

## 3. Linux

Les paquets x86_64 ont été construits sur Ubuntu 22.04 (glibc 2.35). Les bibliothèques système compatibles, notamment libstdc++ et libgcc, restent nécessaires. Le DEB vise Debian, Ubuntu et distributions dérivées compatibles ; toutes les distributions ne sont pas testées.

### DEB (recommandé pour une installation permanente)

Ouvrez le fichier `.deb` avec votre gestionnaire de paquets puis choisissez Installer. Si nécessaire, dans un terminal ouvert dans le dossier du téléchargement :

```sh
sudo apt install ./libreged-ng_1.0.1_amd64.deb
```

Lancez LibreGED NG depuis le menu des applications. Le DEB fournit également l'assistant de récupération et les commandes serveur. Aucun service réseau n'est activé automatiquement.

### AppImage (sans installation du programme)

Dans les propriétés du fichier, autorisez son exécution puis ouvrez-le. En terminal, depuis son dossier :

```sh
chmod +x LibreGED-NG-1.0.1-x86_64.AppImage
./LibreGED-NG-1.0.1-x86_64.AppImage
```

Si FUSE n'est pas disponible, essayez `./LibreGED-NG-1.0.1-x86_64.AppImage --appimage-extract-and-run`. Le DEB et l'AppImage seule utilisent le même profil par défaut ; fermez l'application avant de passer de l'un à l'autre. Aucun Python à installer.

## 4. macOS Intel

Dans le menu Apple → À propos de ce Mac, vérifiez la présence d'un processeur Intel. Ouvrez le DMG, glissez `LibreGED NG.app` dans Applications puis ouvrez l'application. Le navigateur habituel et un contrôleur graphique sont utilisés.

L'application est signée ad hoc, non notarisée par Apple. Gatekeeper peut refuser son ouverture. Ne désactivez pas Gatekeeper ; si l'application reste bloquée, contactez le mainteneur. Le fonctionnement complet sur Mac physique reste à confirmer.

## 5. Édition portable (les trois systèmes)

Extrayez **toute** l'archive dans un dossier local accessible en écriture. Ne lancez pas depuis le gestionnaire d'archives. Conservez ensemble le programme, `LibreGED.portable`, `Data`, `Documents` et `Sauvegardes` ; sous Windows, gardez aussi `_internal`.

- Windows : ouvrez `LibreGED.exe`.
- Linux : ouvrez l'AppImage, autorisez son exécution si nécessaire.
- Mac : ouvrez `LibreGED NG Portable.app` dans le dossier extrait, sans la déplacer seule dans Applications.

Au premier lancement, sélectionnez le mode autonome et le dossier Documents proposé. Quittez le moteur et Companion avant de déplacer le dossier entier ou d'éjecter le support. Un chemin choisi hors du dossier portable reste absolu. Le portable ne garantit ni absence de traces ni chiffrement des documents ; gardez une sauvegarde indépendante. Le passage entre systèmes différents et les volumes FAT/exFAT ou réseau ne sont pas validés. Ne l'utilisez pas comme service serveur.

## 6. Premier démarrage

Choisissez le mode autonome (« Sur mon ordinateur »), puis un dossier de documents accessible. Pour découvrir le logiciel, commencez avec quelques copies de fichiers sans importance. L'application indexe la bibliothèque et ouvre son interface dans le navigateur ou une fenêtre dédiée. L'accès autonome est limité au poste, sans Internet. Protégez votre session système.

Pour rejoindre une bibliothèque réseau existante, aucun LibreGED à installer sur le client : ouvrez l'adresse HTTPS donnée par l'administrateur, puis connectez-vous. Ne passez pas outre une alerte de certificat.

## 7. Mise à jour, désinstallation et dépannage

Sauvegardez la bibliothèque et vérifiez la restauration. Quittez le moteur et Companion avant de remplacer le programme. Ne supprimez jamais le profil ni le dossier de documents pour résoudre une erreur de lancement. Les profils installés sont distincts du programme : Linux `$XDG_DATA_HOME/LibreGED-NG` ou `~/.local/share/LibreGED-NG`, Windows `%LOCALAPPDATA%\LibreGED-NG`, macOS `~/Library/Application Support/LibreGED-NG`. En portable, conservez tout le dossier.

Si le dossier documentaire est indisponible, arrêtez LibreGED et vérifiez le disque, le montage ou les permissions. Ne remplacez pas un NAS absent par un dossier vide. Si la fenêtre est fermée mais le moteur actif, retrouvez le contrôleur ou l'icône de notification et choisissez Quitter.

Pour vérifier un fichier, comparez son SHA-256 à celui du fichier `.sha256` publié (Linux : `sha256sum -c nom-du-fichier.sha256` ; macOS : `shasum -a 256 -c nom-du-fichier.sha256` ; Windows PowerShell : `Get-FileHash -Algorithm SHA256 chemin-du-fichier`). Exécutez les commandes depuis le dossier concerné. Une empreinte valide vérifie l'intégrité, pas une signature d'éditeur.

[Étape suivante : utiliser LibreGED NG](GUIDE_UTILISATEUR.md).
