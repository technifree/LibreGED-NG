# LibreGED NG 1.0.0 : Windows x64

> 1.0.0 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

Cette archive contient les sources et les outils de construction, pas un EXE déjà compilé. La version alpha2.5 a été validée sur LMDE/Cinnamon/X11, en DEB et AppImage. L'alpha3 ajoute la distribution Windows sans modifier les formats de documents, métadonnées, profils ou sauvegardes. Les essais alpha3 ont été déclarés concluants sous Windows ; la révision alpha4 doit être recompilée et validée.

## Installation prévue pour l'utilisateur final

- Windows 10/11 x64 (ARM64 et x86 non ciblés dans cette révision).
- Un installateur EXE Inno Setup 6, FR/EN, par utilisateur, sans demande d'élévation UAC. Aucun Python, pip, PowerShell ou environnement de développement à installer sur le poste final.
- Programme : `%LOCALAPPDATA%\Programs\LibreGED NG`. Profil : `%LOCALAPPDATA%\LibreGED-NG`. Bibliothèque : dossier indépendant choisi lors de la première configuration. Ne pas placer les documents ou le profil dans le dossier du programme.
- Menu Démarrer : groupe LibreGED NG contenant `LibreGED NG` et `LibreGED NG (Récupération)` (en anglais, Recovery). Les parenthèses remplacent les deux-points, interdits dans les noms de fichiers de raccourcis Windows. Un raccourci Bureau est facultatif.
- Pas de service système, de démarrage automatique, de changement du navigateur par défaut ni de modification du pare-feu. Le mode autonome reste limité à la boucle locale.
- L'installation et la désinstallation demandent de quitter LibreGED et le Companion si un processus tient le mutex de présence. Le programme d'installation n'arrête pas de force une application active. Il ne contient pas de règle de suppression des bibliothèques ou profils. La vérification en session Windows multiple reste à faire.
- Le navigateur Edge installé est prioritaire pour la fenêtre applicative privée ; Chrome, Vivaldi, Brave et Chromium sont également recherchés. Aucun navigateur embarqué ou téléchargé. En l'absence de navigateur compatible, le navigateur habituel est utilisable avec le contrôleur de secours, sans réactivation garantie des onglets. Le mode réseau reste accessible depuis un navigateur normal.
- Le Companion intégré sert à l'ouverture et à la modification native en mode autonome ; les associations de fichiers du système restent nécessaires. LibreOffice est facultatif pour la prévisualisation Office. Le Companion distant autonome et la mise en service réseau définitive feront l'objet des étapes ultérieures. Aucun enregistrement automatique du protocole `libreged://` susceptible d'écraser un Companion existant dans ce paquet.

## Option recommandée : GitHub Actions (depuis Linux)

Créer un dépôt GitHub privé dédié aux sources de LibreGED NG, ou utiliser le dépôt LibreGED NG existant s'il a déjà été créé. Ne pas utiliser le dépôt LibraMail. Placer les **fichiers extraits** à la racine (notamment `.github/workflows/windows-build.yml`, `packaging/`, `server.py`, `web/`, `companion/`). Ne pas publier de bibliothèques documentaires ni de profils, certificats, journaux ou sauvegardes. L'archive est une distribution de sources, pas un historique Git.

Le workflow `LibreGED NG - Windows x64` se déclenche sur un push de `main`, `dev-0.7.0-alpha3` `dev-0.7.0-alpha4` ou `dev-0.8.0` et peut également être lancé manuellement quand il est présent sur la branche par défaut. Il utilise un runner Windows Server 2022 x64, Python 3.13 x64 et le compilateur Inno Setup 6 du runner. Il n'effectue aucune publication GitHub Release, ne demande pas de secret et dispose de permissions de lecture seules pour le dépôt.

Le pipeline exécute les tests Windows ciblés, compile le moteur et le lanceur graphique partageant un runtime, réalise l'autodiagnostic du binaire, teste le moteur et le canal interprocessus, produit l'installateur, puis installe/désinstalle/réinstalle dans l'environnement jetable avec une bibliothèque de test extérieure au programme. L'artefact `LibreGED-NG-Windows-x64` est téléchargeable dans le résumé d'un run réussi, et contient l'EXE, son SHA-256 et le rapport de compilation. Si le compilateur Inno Setup est absent, le workflow échoue explicitement. Les actions et dépendances devront être verrouillées pour la publication définitive.

## Option locale : construction sur Windows

Seulement pour le développeur : installer Python 3.13 x64 avec Tcl/Tk, et Inno Setup 6 (6.3 ou ultérieur ; 6.7 utilisé par le runner prévu). Ouvrir PowerShell dans le dossier des sources extraites, puis :

```powershell
py -3.13 -m venv .venv-build
$PythonBuild = Join-Path (Get-Location) '.venv-build\Scripts\python.exe'
& $PythonBuild -m pip install -r packaging/requirements-build.txt
& $PythonBuild libreged_launcher.py --desktop-diagnostic
& $PythonBuild tests/smoke_windows_ipc.py
& $PythonBuild tests/smoke_windows_window.py
```

Le dernier essai est interactif, ouvre une fenêtre dédiée dans un profil de navigateur temporaire, utilise des documents temporaires et demande une session graphique Windows normale. Il peut signaler que Windows refuse la mise au premier plan : dans ce cas contrôler l'action manuelle depuis l'icône. Ne pas exécuter ce test dans une session de production si un outil de sécurité d'entreprise interdit le lancement d'un navigateur isolé.

Si les tests réussissent :

```powershell
& $PythonBuild packaging/build.py
& $PythonBuild packaging/build_windows.py
```

En cas de compilateur non détecté, utiliser `--iscc 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'` avec le vrai chemin. Le résultat attendu est `dist\windows-packages\LibreGED-NG-1.0.0-windows-x64-setup.exe` et le fichier `.sha256` associé. Ne pas poursuivre si une commande échoue. Le test `packaging/smoke_windows_install.py` est exclusivement réservé au runner GitHub Actions jetable, jamais à un poste réel.

Pour le test de la fenêtre compilée, avant installation :

```powershell
& $PythonBuild tests/smoke_windows_window.py --binary dist/LibreGED-NG/LibreGED.exe
```

## Recette sur un Windows de test, idéalement une VM sans Python

1. Vérifier la somme SHA-256 de l'installateur (`Get-FileHash -Algorithm SHA256 <fichier>`). L'EXE alpha n'est pas signé Authenticode : SmartScreen peut avertir. Ne pas désactiver les protections Windows ; utiliser uniquement le fichier de test dont la provenance a été vérifiée.
2. Installer par double-clic en français, vérifier les deux raccourcis, et l'absence de console ou de demande d'élévation normale.
3. Lancer LibreGED, choisir une nouvelle bibliothèque temporaire en mode local, importer et prévisualiser un document (Office si LibreOffice est installé).
4. Vérifier la fenêtre sans barre d'adresse, cinq clics sur l'icône de notification, réduction et second lancement depuis le menu : aucune duplication de fenêtre ni du moteur. Vérifier le menu natif, les thèmes clair/sombre et la visibilité dans la zone de notification ou son débordement.
5. Fermer la fenêtre, vérifier que l'icône subsiste puis rouvrir ; sélectionner un document et vérifier que sa sélection est conservée lors d'une simple réactivation.
6. Ouvrir un document via Companion, modifier puis réintégrer ; créer une sauvegarde chiffrée et la restaurer dans un dossier de test distinct. Vérifier le raccourci de récupération une fois le moteur arrêté.
7. Quitter depuis l'icône ; relancer sans erreur de verrou ; vérifier les documents, tags et paramètres. Vérifier le fonctionnement local sans connexion Internet.
8. Essayer de lancer l'installateur quand LibreGED fonctionne : il doit demander de fermer l'application. Quitter proprement, effectuer une réinstallation puis désinstaller le logiciel. Vérifier la conservation de la bibliothèque et du profil, puis réinstaller et retrouver les documents. Ne jamais tester avec une bibliothèque de production.

## Détails d'architecture

- `LibreGED.exe` est le lanceur sans console ; `LibreGED-NG.exe` est le moteur et l'entrée CLI de diagnostic. Les deux partagent `_internal/` et les ressources PyInstaller. Le lanceur crée le moteur console avec des flux redirigés et `CREATE_NO_WINDOW`. L'arrêt Windows transmet QUIT sur un canal d'entrée hérité privé ; la fermeture du canal déclenche aussi l'arrêt. Pas de `TerminateProcess` en fonctionnement normal. Le contrôleur attend la sortie du moteur. Le verrou `.instance.lock` n'est jamais supprimé.
- Deux événements Win32 et un mutex, spécifiques à l'identifiant de sécurité de l'utilisateur et au chemin canonique du profil, transmettent OPEN/SHOW dans la session Windows. Le verrou du moteur reste indépendant et protège également contre une seconde session. Les événements ne transportent ni URL ni ordre de fermeture du moteur.
- La fenêtre locale n'est identifiée ni par son titre ni par le nom du navigateur seul : la classe de fenêtre, le propriétaire du processus, le profil navigateur exact et l'argument d'application locale doivent correspondre. Windows peut refuser la mise au premier plan selon sa politique de focus ; le logiciel demande alors l'attention via la barre des tâches au lieu de créer un doublon.
- Menu Win32 natif Pystray ; masquage du contrôleur seulement si le Shell confirme la présence de l'icône, retour au contrôleur si indisponible. Le rendu (notamment sombre) est celui autorisé par le système et reste à vérifier. Les nouvelles dépendances Windows sont pywin32, psutil, Pystray et Pillow. D-Bus et Xlib restent réservés à Linux.

## English summary

Windows x64 release candidate, source only. Build on a real Windows x64 host using Python 3.13/Tk, Inno Setup 6, or the supplied private GitHub Actions workflow. The per-user installer uses `%LOCALAPPDATA%\Programs\LibreGED NG`, separate from `%LOCALAPPDATA%\LibreGED-NG` and the selected document directory. It creates two Start menu shortcuts, does not require elevation, and does not force-close the application or delete user data. The graphical launcher and console engine share one PyInstaller runtime; the engine is stopped through an inherited private pipe. The native Win32 tray and dedicated Edge/Chromium application window remain to be tested on a real Windows desktop. No Windows binaries or signature are supplied in this source archive. Do not distribute to end users until the Windows build, clean-machine installation, actual GUI behaviour, encrypted backup, restore, uninstall and reinstall have passed.

## Archive portable

Après compilation native réussie : `python packaging/build_portable.py`. Le ZIP autonome est créé dans `dist/portable-packages`. Le workflow Windows inclut également cette archive et teste le déplacement d'une bibliothèque réelle à partir du binaire extrait, sans installation. Extraire entièrement le ZIP et lancer `LibreGED.exe`. Voir `PORTABLE.md`.

## Windows 1.0.1 — runtime prerequisite / Prérequis

Windows 10/11 x64 and compatible Windows Server require the Microsoft Visual C++
v14 Redistributable (x64), installed centrally. Install the supported version
from https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/
if missing. The UCRT is a Windows component. No app-local UCRT or VC runtime
DLLs are intentionally distributed. Installation of this system prerequisite
may require administrator rights; subsequent use is offline.

Windows 10/11 x64 et Windows Server compatibles : installer si nécessaire le
redistribuable Microsoft Visual C++ v14 x64 depuis la page officielle ci-dessus.
Cette opération peut nécessiter un administrateur. LibreGED NG fonctionne ensuite
hors connexion. Python n'est pas nécessaire sur le poste utilisateur.
