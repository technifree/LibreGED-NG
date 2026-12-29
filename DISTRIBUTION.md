# LibreGED NG — Distribution autonome

> RC1 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

Version courante des sources : 0.8.0-alpha4 (candidat technique Server Linux, voir `SERVER.md`). Les quatre constructions alpha4 ont réussi en CI ; la recette macOS sur poste réel reste ouverte. Voir `WINDOWS.md`, `MACOS.md`, `PORTABLE.md` et `RELEASE_CHECKLIST.md`. Les sections ci-dessous décrivent les jalons Linux historiques ; le DEB et l’AppImage alpha2.5 ont été validés par Vince sur LMDE/Cinnamon/X11 avec Vivaldi.

## Statut de cette livraison

Cette archive est une **archive de sources de développement**, pas un paquet d'installation autonome. Elle reprend la version fonctionnellement validée 0.6.0. Les formats documentaires, sauvegardes, comptes et protocole Companion restent communs. Les profils portables marqués enregistrent désormais leurs chemins internes relativement au dossier portable ; les profils installés ne sont pas convertis.

L’alpha1 a été compilée et validée sur LMDE. Le DEB et l’AppImage de l’alpha2 ont été construits puis lancés sur LMDE par l’utilisateur. L’alpha2.1 corrige les intitulés, la préparation AppImage et ajoute une zone de notification X11 optionnelle. L’alpha2.2 corrige les tags ; les tags et l’icône X11 ont été validés sur LMDE. L’alpha2.3 introduit le menu natif D-Bus et la réactivation locale du contrôleur. Les binaires de cette révision doivent encore être compilés et testés sur le poste cible : PyInstaller, appimagetool et les dépendances de la zone de notification sont indisponibles dans l’environnement de préparation. Les essais de construction y utilisent une arborescence de test. Ne pas publier de binaire avant la recette réelle.

## Architecture retenue

- Un point d'entrée `libreged_launcher.py` commun au moteur, au Companion intégré et à la récupération graphique.
- Démarrage normal avec profil persistant distinct des exécutables ; un marqueur LibreGED.portable adjacent au programme ou au conteneur externe active le profil portable Data. Les scripts historiques `DEMARRAGE.*` restent inchangés.
- `--companion --stdin-ticket` utilise le même exécutable quand l'application est figée ; le ticket n'est pas placé dans la ligne de commande.
- `--recovery` ouvre la fenêtre graphique de récupération avec le profil installé ou portable détecté. `--data` sélectionne un profil de test.
- `--self-check` contrôle réellement SQLite, le chiffrement AES-GCM, les imports Tkinter, TLS et les ressources Web nécessaires ; aucune donnée utilisateur n'est créée par cette commande.
- Construction PyInstaller en mode **onedir**, avec un dossier contenant le moteur et ses bibliothèques. On conserve les ressources Web locales et le ZIP du Companion réseau. Le ZIP autonome historique du Companion reste inchangé ; son enregistrement système sur les clients réseau sera traité par les installateurs.
- Le navigateur et les logiciels de traitement natifs restent des applications système. LibreOffice, les outils PDF et les pilotes/scanners restent des extensions facultatives ; ils ne sont pas inclus dans cette première construction. La restauration du chemin de bibliothèques Linux pour ces outils est préparée. Les particularités des sous-processus natifs Windows/macOS doivent encore être vérifiées.

Le mode onedir est choisi pour faciliter le diagnostic et éviter une extraction intégrale de l'application à chaque lancement. Il ne faut pas déplacer l'exécutable seul hors de son dossier.

## Contrôle des sources (LMDE, développeur)

Décompresser l'archive, ouvrir un terminal dans son dossier et exécuter :

```bash
python3 libreged_launcher.py --self-check
python3 packaging/smoke_distribution.py
python3 -m unittest discover -s tests -p test_distribution_runtime.py
```

Le premier contrôle retourne `frozen: false` (normal pour les sources), `crypto: true`, `resources: true`. Le deuxième crée une bibliothèque temporaire isolée, lance le moteur, consulte l'API et les ressources, redémarre avec le même profil et vérifie que le document est intact. Les fichiers de test sont supprimés ensuite.

## Construire sur LMDE / Debian / Ubuntu (développeur)

La construction initiale requiert Internet pour récupérer les dépendances, **pas l'exécution ultérieure du paquet**. Installer les composants de compilation nécessaires si absents :

```bash
sudo apt install python3-venv python3-tk
python3 -m venv .venv-build
.venv-build/bin/python -m pip install -r packaging/requirements-build.txt
.venv-build/bin/python packaging/build.py
```

Ne pas utiliser `sudo pip`. Ne pas placer une bibliothèque ou un profil dans `build/` ou `dist/` : ces dossiers sont réservés aux produits de compilation et peuvent être remplacés. Le script contrôle le point d'entrée source, compile sur le système courant, vérifie le binaire et lance le scénario de persistance sur un profil temporaire. Si une étape échoue, ne pas distribuer le résultat. Après réussite, le rapport `dist/LibreGED-NG/build-report.json` indique les versions et l'architecture effectivement utilisées.

Le résultat est `dist/LibreGED-NG/LibreGED-NG` avec ses dépendances dans le même dossier. Tester ensuite :

```bash
./dist/LibreGED-NG/LibreGED-NG --self-check
```

Cette fois, `frozen` doit être `true`. Pour éviter tout impact sur une bibliothèque existante, tester le premier démarrage avec un profil distinct :

```bash
./dist/LibreGED-NG/LibreGED-NG --data "$HOME/.local/share/LibreGED-NG-test-v070" --port 8769
```

Choisir une bibliothèque de test distincte dans l'assistant. Fermer normalement le moteur avant de tester le lanceur de récupération :

```bash
./dist/LibreGED-NG/LibreGED-NG --recovery --data "$HOME/.local/share/LibreGED-NG-test-v070"
```

Le mode en ligne de commande reste disponible pour le diagnostic. Les raccourcis Linux utilisent désormais le contrôleur graphique `--desktop`.

## Windows et macOS (construction native à valider)

Sur Windows, utiliser Python 3.13 avec Tcl/Tk, créer un environnement virtuel (`py -3.13 -m venv .venv-build`), installer les exigences avec `.venv-build\Scripts\python.exe -m pip install -r packaging/requirements-build.txt`, puis lancer `.venv-build\Scripts\python.exe packaging/build.py`.

Sur macOS, utiliser une distribution Python native avec Tcl/Tk (architecture Intel ou Apple Silicon), puis les mêmes commandes que sous Linux pour la création du venv et le script `packaging/build.py`. Ne pas mélanger les architectures. PyInstaller ne réalise pas de compilation croisée ; chaque artefact doit être produit et testé sur le système cible.

La recette de distribution finale doit inclure un poste propre, sans Python, et vérifier premier démarrage, Companion, récupération, sauvegarde chiffrée, mode réseau sécurisé, mise à jour et désinstallation sans perte de documents. Le constructeur APP/DMG candidat et les raccourcis Desktop sont préparés. La validation macOS, la signature Windows et la notarisation macOS restent à réaliser. Sous Linux, la compatibilité glibc et les bibliothèques système doivent être vérifiées sur les distributions cibles avant de fabriquer DEB/AppImage. Les versions exactes des dépendances de compilation devront être verrouillées, et les licences des bibliothèques redistribuées incluses avant la publication.

Documentation de référence : https://pyinstaller.org/en/stable/runtime-information.html et https://pypi.org/project/pyinstaller/.

## English summary

This development source archive prepares native, one-directory PyInstaller builds. It is not yet a standalone binary or installer. Build on the target operating system using a Python virtual environment with Tcl/Tk and `packaging/requirements-build.txt`, then execute `packaging/build.py`. The builder runs the source and frozen self-checks and a temporary-profile HTTP startup/restart smoke test. Keep the whole output directory together. Run `LibreGED-NG --recovery` for graphical recovery, or add `--data PATH` to select an isolated test profile. The existing source and legacy launchers remain available. No database or backup format migration is introduced. Native bundles, signing, installer integration and clean-machine tests remain outstanding.

## Alpha2.1 : construire les paquets Linux

Après compilation avec `packaging/build.py`, exécuter :

```bash
.venv-build/bin/python packaging/build_linux.py --format deb
```

Le DEB et sa somme SHA-256 sont créés dans `dist/linux-packages`. Le script refuse un bundle non validé, de version différente ou contenant des liens symboliques externes. Le paquet installe le moteur sous `/opt/libreged-ng`, le lanceur `/usr/bin/libreged-ng`, les deux entrées du menu et l’icône existante. Il ne contient pas de script de maintenance qui modifie les profils. Le mode normal utilise le profil installé par défaut (`$XDG_DATA_HOME/LibreGED-NG`, sinon `~/.local/share/LibreGED-NG`). Le profil de test alpha1 n’est pas repris implicitement. Fermer LibreGED et le Companion avant toute mise à jour ou désinstallation. Les profils et documents externes au paquet sont conservés. Le navigateur système reste requis; LibreOffice est facultatif. Le DEB déclare une dépendance glibc conservatrice correspondant à la machine de compilation et les bibliothèques graphiques usuelles; la couverture des dépendances reste à vérifier sur un système vierge.

Pour une recette isolée du menu graphique : démarrer `libreged-ng --desktop --data "$HOME/.local/share/LibreGED-NG-test-v070-alpha2" --port 8770`. Le contrôleur permet d’ouvrir le navigateur, d’arrêter le moteur ou de passer à la récupération après arrêt. Le menu indépendant de récupération permet aussi de travailler si le moteur ne démarre plus. Depuis l’alpha2.3, le panneau StatusNotifierItem/DBusMenu est prioritaire. À défaut, un clic sur l’icône XEmbed ouvre le contrôleur, sans menu Tk. En l’absence d’icône ou en cas de perte du panneau, le contrôleur reste ou redevient visible. Le mode `--desktop --no-tray` permet de retrouver les commandes, même avec une instance déjà active. Un second lancement graphique du même profil rouvre le navigateur via le contrôleur existant, sans démarrer un autre moteur. Le verrou du moteur reste indépendant. Voir le chapitre alpha2.3 ci-dessous.

### AppImage

Le constructeur peut produire l’AppDir seul :

```bash
.venv-build/bin/python packaging/build_linux.py --format appdir --output dist/appdir-test
```

Pour créer l’image, obtenir l’outil officiel appimagetool adapté à l’architecture (https://github.com/AppImage/appimagetool/releases), vérifier sa provenance et le rendre exécutable. Pour une AppImage, le constructeur crée désormais son propre AppDir temporaire et ne touche pas aux anciens AppDir. Pour `--format appdir` seul, un dossier de sortie neuf reste requis :

```bash
.venv-build/bin/python packaging/build_linux.py --format appimage --appimagetool /chemin/vers/appimagetool --output dist/appimage-release
```

Le script utilise le mode extraction/exécution pour contrôler l’image et fournit une somme SHA-256. L’AppImage ne nécessite pas d’installation de Python mais dépend des bibliothèques système compatibles et, selon le runtime, de FUSE ou du mode extraction/exécution. Les profils ne sont pas inclus dans l’image; DEB et AppImage partagent le profil par défaut ; depuis alpha2.3, un second lancement graphique réactive le contrôleur existant. Ne pas lancer deux moteurs indépendants. La récupération est également accessible depuis le contrôleur graphique. Aucun AppImage réel n’a été construit dans l’environnement de préparation.

### English summary — Linux packaging

Build the native bundle first, then run `packaging/build_linux.py --format deb`. The package installs only application files and desktop shortcuts, not user data. The graphical controller opens the browser and stops the server or opens recovery. Close all instances before upgrading or removing the package. `--format appdir` stages an AppDir; `--format appimage --appimagetool PATH --output NEW_DIRECTORY` builds and checks an AppImage using a separately obtained official tool. Actual frozen packages, clean-machine dependency checks, older-glibc compatibility and third-party redistribution notices remain to be validated before public release.

## Alpha2.1 : mise à jour et raccourcis

- Le DEB possède exactement deux fichiers `.desktop` : LibreGED NG et LibreGED NG : Récupération (LibreGED NG: Recovery en anglais). Les noms de fichiers des raccourcis restent identiques à ceux de l’alpha2 : la mise à jour remplace ces fichiers sans toucher aux données.
- L’application Web installable (PWA) porte le nom « LibreGED NG : Web ». Un raccourci PWA précédemment installé peut rester dans le menu. Le paquet ne modifie ni ne désinstalle les applications enregistrées par le navigateur. Vérifier l’origine d’un éventuel raccourci résiduel, puis le retirer via le navigateur s’il s’agit bien d’une PWA redondante.
- Mettre à jour l’environnement de compilation avec `python -m pip install -r packaging/requirements-build.txt` avant de reconstruire. Pystray 0.19.5 et python-xlib 0.33 sont épinglés pour le backend Xorg ; Pillow est utilisé pour l’icône. L’autodiagnostic affiche `tray_modules: true` lorsque les modules sont détectés et les contrôles d’import/image passent. Cela ne garantit pas la disponibilité du panneau système.
- Les dépendances sont embarquées par le constructeur PyInstaller. Elles ne doivent pas être installées manuellement par l’utilisateur du DEB/AppImage. Les licences LGPL de pystray et python-xlib ainsi que les notices de Pillow et des autres dépendances restent à intégrer et à auditer avant publication.
- L’outil appimagetool est vérifié avant préparation. Les constructions AppImage utilisent des répertoires temporaires privés et nettoyés en sortie normale ou en cas d’erreur ; un arrêt brutal peut laisser des répertoires temporaires sans bloquer la reprise. Un ancien AppDir explicitement créé n’est jamais supprimé.

English: the DEB has only the main and Recovery entries. An existing browser-installed PWA may still appear separately; it is now named LibreGED NG : Web. Since alpha2.3 the native session-bus menu is preferred. The XEmbed fallback opens the graphical controller rather than a Tk menu. If the panel is unavailable or disappears, the controller is shown instead. Use `--desktop --no-tray` to reveal controls even when a controller already exists. Update build requirements, rebuild and test the actual native packages. AppImage preflight and private staging make retries safe without deleting old AppDirs.


## Alpha2.3 : menu natif et cycle de vie (Linux)

- Le menu est décrit par StatusNotifierItem (`org.kde.StatusNotifierItem`) et `com.canonical.dbusmenu`, via `dbus-next==0.2.3` (MIT). Le bureau dessine le menu selon ses propres possibilités et son thème. Ce protocole ne garantit pas la prise en charge par tous les panneaux, ni la visibilité effective d’un indicateur enregistré. Le contrôleur est masqué après confirmation de la présence du host et de l’enregistrement de l’indicateur. Si le host disparaît, le contrôleur revient.
- À défaut de host D-Bus, XEmbed reste disponible sur X11 : l’icône confirmée ouvre la fenêtre des commandes (pas de menu Tkinter). Sans panneau compatible, cette fenêtre reste affichée. Un lancement en terminal affiche `tray=native` ou `tray=xembed` lorsque le backend est accepté. Le mode `libreged-ng --desktop --no-tray` révèle la fenêtre même si le contrôleur tourne déjà ; l’action du raccourci « Commandes LibreGED » permet aussi ce repli sur les menus qui prennent en charge les Desktop Actions.
- Les commandes D-Bus sont traduites FR/EN selon la langue du système. La dépendance est embarquée lors de la compilation et non installée séparément chez l’utilisateur. Elle fait partie des notices de licence à vérifier avant publication.
- Sous Linux, un socket Unix abstrait, spécifique à l’UID et au chemin canonique du profil, transmet uniquement OPEN et SHOW. Les deux côtés vérifient les identifiants du pair (`SO_PEERCRED`). Aucune commande réseau, aucun jeton de configuration ni URL n’est transmis sur ce canal. Le verrou `.instance.lock` n’est jamais supprimé, reste détenu par le moteur, et ne dépend pas du canal de réactivation. Après arrêt du contrôleur, le noyau libère automatiquement le socket.
- Quitter envoie SIGTERM au moteur que le contrôleur a lui-même lancé, attend sa sortie puis ferme le contrôleur. SIGTERM/SIGINT reçus par le contrôleur suivent aussi cette procédure. Aucune terminaison forcée de processus tiers, ni suppression de verrou. Les opérations du moteur suivent leur mécanisme normal d’arrêt. Un arrêt brutal du contrôleur (SIGKILL, panne) n’est pas assimilable à un arrêt propre.
- Fermer explicitement l’alpha2.2 (icône ou contrôleur) et le Companion avant mise à jour. Les anciennes versions n’implémentent pas le socket de réactivation ; le nouveau contrôleur signale un verrou déjà détenu au lieu d’ouvrir arbitrairement un serveur sur un port présumé. Une mise à jour DEB ne termine pas automatiquement un moteur actif, afin de ne pas interrompre un travail en cours. Un second lancement d’alpha2.3 ou ultérieure réutilise le contrôleur existant, même si une autre version du paquet a été installée entre-temps. Pour utiliser le nouveau binaire, quitter puis relancer.
- Aucun changement des formats de sauvegarde, des métadonnées ni du moteur documentaire (hors numéro de version). Le canal de réactivation et le menu natif de cette révision sont Linux uniquement. Windows/macOS restent à traiter dans les prochaines révisions.

Contrôle développeur sur LMDE (avec dépendances de compilation à jour) :

```bash
python -m unittest discover -s tests -p 'test_desktop*.py' -v
dbus-run-session -- python tests/smoke_native_tray_dbus.py
```

Le deuxième test utilise un bus de session isolé et un watcher de test, sans toucher au panneau courant. Il vérifie le protocole réel, pas le rendu Cinnamon. Tester ensuite le DEB et l’AppImage : clic du menu, thème clair/sombre, second lancement, fermeture du navigateur puis réouverture, arrêt par l’icône, redémarrage, données intactes, récupération. `--self-check` affiche `native_tray_modules: true` si l’interface et ses modules sont disponibles. La compilation PyInstaller et le menu Cinnamon réel restent à valider sur le poste cible.

English: alpha2.3 prefers a native StatusNotifierItem/DBusMenu host; XEmbed falls back to the graphical controller. Linux duplicate graphical launches activate the existing controller using a same-UID local Unix socket while preserving the engine lock. `--desktop --no-tray` reveals the controller. Quit waits for the owned child to stop. Exit alpha2.2 before upgrading: older controllers cannot receive activation. Do not remove the engine lock or kill an arbitrary process. Native panel rendering and frozen builds remain target-host validation tasks.


## Alpha2.4 : fenêtre unique en mode autonome (historique)

- Sur Linux X11 avec un gestionnaire de fenêtres EWMH, LibreGED détecte un navigateur compatible installé (Chromium, Chrome, Brave, Edge) et le lance en mode application, sans barre d'adresse ni onglets. Seul Chromium a été validé dans les essais Xvfb/Openbox. Aucune installation automatique de navigateur, aucune modification du navigateur par défaut, aucune désactivation du sandbox et aucun port de débogage.
- Le profil navigateur dédié `desktop-browser/` dans le profil LibreGED est privé (mode 0700) et distinct du navigateur habituel. Il ne fait pas partie des archives documentaires. Les préférences du navigateur habituel ne sont pas importées. Les documents et les réglages enregistrés dans la GED restent inchangés.
- Le second lancement du même profil et l'action Ouvrir de la zone de notification réactivent la fenêtre par son WM_CLASS spécifique au profil. Pas de nouvelle navigation si elle existe. Si la fenêtre est fermée, une seule nouvelle fenêtre est créée ; le moteur reste actif. Les clics durant le démarrage sont regroupés. Quitter ferme la fenêtre dédiée et arrête le moteur ; aucune fenêtre du navigateur habituel n'est fermée. Le contrôle D-Bus annonce `ItemIsMenu=false` afin de permettre l'activation primaire ; le bureau décide de la présentation du clic et du menu contextuel. Si le host ne gère pas le menu, les commandes restent accessibles par le contrôleur.
- Sans navigateur compatible, sous Wayland natif, ou sans gestionnaire EWMH, le navigateur système reste disponible ; la réactivation d'un onglet déjà ouvert n'y est pas garantie. Pour forcer le navigateur normal, quitter LibreGED puis lancer `libreged-ng --desktop --browser`. En cas d'échec du lancement de la fenêtre dédiée, le contrôleur réapparaît et le bouton Ouvrir permet un repli explicite. Le mode réseau HTTPS conserve le navigateur habituel.
- Fermer l'alpha2.3 avant d'installer l'alpha2.4, puis reconstruire DEB et AppImage comme précédemment. Aucun nouveau module Python n'est requis.

Recette ciblée (en environnement de développement Linux disposant de Chromium, Xvfb, Openbox et Xlib ; exécuter comme utilisateur ordinaire) :

```sh
python -m unittest discover -s tests -p 'test_desktop_window.py'
# Session X11 jetable, ne pas lancer Openbox sur la session Cinnamon active.
XDG_SESSION_TYPE=x11 xvfb-run -a sh -c 'openbox >/dev/null 2>&1 & sleep 1; python tests/smoke_desktop_window_linux.py'
XDG_SESSION_TYPE=x11 xvfb-run -a sh -c 'openbox >/dev/null 2>&1 & sleep 1; python tests/smoke_desktop_setup_window_linux.py'
dbus-run-session -- python tests/smoke_native_tray_dbus.py
```

La fenêtre réelle sous Cinnamon, les builds PyInstaller/DEB/AppImage finaux, les autres navigateurs et Wayland restent à valider sur le poste cible.

English: alpha2.4 uses an installed Chromium-compatible browser in a dedicated local application window on EWMH X11. Repeated launches focus the existing window without navigation; closing it keeps the engine running. Network mode and unsupported desktops retain normal browser access. No embedded browser, no browser sandbox override, no change to document or backup formats. The private browser profile is not included in document backups. Exit alpha2.3 before upgrading. Native Cinnamon rendering and frozen binaries remain target-host validation tasks.


## Alpha2.5 : Vivaldi et repli explicite

Cette révision ajoute Vivaldi aux navigateurs détectés sur Linux X11, sans changer le navigateur par défaut ni installer un navigateur. Les conditions EWMH/X11 restent nécessaires. Le diagnostic peut être exécuté avant toute compilation et ne crée aucun profil :

```sh
python libreged_launcher.py --desktop-diagnostic
```

`mode=application`, `reason=app`, `browser=/usr/bin/vivaldi-stable` (ou un autre exécutable compatible) indique qu'un navigateur a été trouvé. Ce contrôle n'atteste pas encore du fonctionnement réel de la fenêtre. `reason` peut également indiquer `no-compatible-browser`, `no-x11-display`, `no-ewmh-window-manager`, `wayland-not-supported`, `platform-not-supported` ou `browser-forced`.

### Vérification sur le bureau cible avant de compiler

Fermer l'ancienne instance LibreGED et seulement ses anciens onglets, conserver les autres fenêtres du navigateur. Depuis les nouvelles sources, utiliser l'environnement Python de compilation déjà préparé. Exécuter le test suivant comme utilisateur ordinaire, dans la session graphique X11 habituelle. Il crée une bibliothèque documentaire, un port et un profil navigateur **temporaires et isolés**. Une fenêtre de test s'ouvre puis se ferme. Il ne faut pas démarrer un autre gestionnaire de fenêtres sur la session Cinnamon.

```sh
python tests/smoke_desktop_window_linux.py
```

Les trois lignes PASS confirment la réactivation cinq fois de la même fenêtre, la fermeture/réouverture sans arrêter le moteur, puis l'arrêt avec libération du port et du verrou. Si le test échoue, transmettre sa sortie avant de reconstruire les paquets. Vivaldi n'a pas été exécuté dans l'environnement de développement de cette révision. Chromium réel sous Xvfb/Openbox a été testé, y compris avec un wrapper qui remplace volontairement `--class`. Le second chemin de reconnaissance exige un PID de l'utilisateur, le profil dédié exact et les arguments d'une application locale ; les fenêtres du navigateur personnel ne sont pas choisies par leur titre. Le mode navigateur de secours n'ouvre plus d'onglets locaux à chaque demande automatique : il affiche le contrôleur et laisse l'utilisateur demander explicitement un nouvel onglet. Le mode réseau classique est conservé.

Aucune dépendance Python supplémentaire. Après succès du test, reconstruire avec `packaging/build.py`, `packaging/build_linux.py --format deb` puis installer le paquet `libreged-ng_0.7.0~alpha2.5_amd64.deb`. Les binaires définitifs, Vivaldi sur Cinnamon et Wayland ne sont pas validés par les essais réalisés ici.

English: alpha2.5 detects Vivaldi command names, can recognize a dedicated window when its browser ignores the requested window class (using the same user's exact isolated profile and local app launch arguments), and prevents repeated automatic local tabs in browser fallback mode. The controller offers explicit reopening instead. The `--desktop-diagnostic` command and isolated source smoke test can be run before building. Real Vivaldi and frozen target binaries remain to be tested.
