# LibreGED NG 0.8.0-alpha4 — candidat Server multiplateforme

Candidat de distribution multiplateforme, basé sur le socle documentaire 0.6.0 validé. Ce dépôt fournit les sources et les constructeurs, pas les binaires. Les formats documentaires et d’archives restent communs ; le mode portable introduit des chemins relatifs dans les profils marqués (ne pas rétrograder ces profils).

## Nouveau : 0.8.0-alpha4 — serveur sans session graphique

Configuration HTTPS non interactive au démarrage, vérification hors ligne et génération d’une unité systemd non-root. Voir [SERVER.md](SERVER.md). Service Windows SCM et recette CI launchd ajoutés en alpha3 ; validation réelle, installateurs finaux et déverrouillage autonome des sauvegardes chiffrées restent nécessaires.

## Historique : 0.7.0-alpha4 — macOS et édition Portable

- **Desktop** : DEB/AppImage Linux et EXE Windows x64 validés dans les révisions alpha2.5 et alpha3. Cette révision ajoute les constructeurs macOS Intel et Apple Silicon (DMG), à compiler et tester.
- **Portable** : ZIP Windows, archive tar.gz contenant l'AppImage Linux et ZIP macOS, avec marqueur et chemins relatifs internes. Voir [PORTABLE.md](PORTABLE.md). Aucun profil installé n'est converti automatiquement. L'AppImage seule conserve son comportement antérieur.
- **Server** : moteur réseau Linux déjà testé ; installation automatisée des services sur les trois OS, HTTPS guidé et recette serveur prévus au jalon 0.8.0. Aucun nouveau paquet Server dans cette révision.
- Candidat macOS : application `.app`, contrôleur graphique et navigateur système ; menu natif et fenêtre dédiée restent à réaliser et tester. Les binaires macOS ne sont pas notarisés. Voir [MACOS.md](MACOS.md).
- Les workflows Windows, Linux x86_64 et macOS (Intel/ARM64) fabriquent des artefacts de test, sans déclencher de publication. Les tests de déplacement de la bibliothèque sont intégrés aux workflows. Voir [DISTRIBUTION.md](DISTRIBUTION.md), [WINDOWS.md](WINDOWS.md) et [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

## Correctifs 0.7.0-alpha2.5 (historique)

Détection de Vivaldi (`vivaldi-stable`, `vivaldi`, `vivaldi-snapshot`) dans la sélection des navigateurs X11. Si le navigateur ignore `--class`, la fenêtre de secours est identifiée par son PID appartenant à l’utilisateur et par les arguments exacts du profil navigateur privé et de l’application locale. Aucun rapprochement par titre de fenêtre ni accès aux onglets personnels. Dans le repli navigateur classique en mode local, la première ouverture est automatique ; les suivantes montrent le contrôleur, sans créer automatiquement d’onglets. Un clic explicite sur Ouvrir permet de rouvrir l’interface si nécessaire. Le mode réseau reste inchangé. `--desktop-diagnostic` indique le navigateur retenu et la cause éventuelle du repli sans démarrer le moteur. Voir le test avant compilation dans `DISTRIBUTION.md`. Vivaldi a ensuite été validé sur LMDE/Cinnamon pour le DEB et l’AppImage.

## Correctifs 0.7.0-alpha2.4 (historique)

Fenêtre applicative locale unique sur Linux X11 avec gestionnaire EWMH et navigateur Chromium compatible déjà installé (Chromium, Chrome, Brave ou Edge). Le lanceur utilise un profil navigateur privé par bibliothèque, sans moteur Chromium embarqué ni désactivation du bac à sable. Le second lancement et l'action Ouvrir de l'indicateur réactivent la fenêtre existante, sans recharger sa page. Fermer cette fenêtre ne coupe pas le moteur ; Quitter ferme la fenêtre dédiée et arrête le moteur. La première configuration passe de l'assistant à la fenêtre documentaire. Si l'environnement est incompatible, le navigateur système reste utilisable ; il peut ouvrir des onglets supplémentaires. Le mode réseau reste un accès navigateur classique. `--desktop --browser` force ce dernier mode au démarrage (après avoir quitté une éventuelle instance existante). Aucun changement de format documentaire. Voir `DISTRIBUTION.md`.

## Correctifs 0.7.0-alpha2.3

Sous Linux, menu natif StatusNotifierItem/DBusMenu prioritaire, repli sur l’icône XEmbed ouvrant le contrôleur graphique, puis contrôleur seul si aucun panneau. Un second lancement du même profil réactive le contrôleur existant via un socket Unix authentifié (UID identique) et rouvre le navigateur. Le verrou documentaire reste indépendant. Quitter ferme le contrôleur après l’arrêt du moteur. `--desktop --no-tray` rend les commandes accessibles. Fermer l’alpha2.2 avant la première mise à jour ; les versions antérieures ne disposent pas de ce canal. Le menu natif réel reste à valider sur le bureau cible. Voir `DISTRIBUTION.md`.

## Correctifs 0.7.0-alpha2.2

Tags : clic accessible à toute profondeur, tag unique immobile et centré, distinction clic/glissement et synchronisation du filtre. La catégorie du raccourci Linux est limitée à Bureautique. Aucun changement de profil.

## Correctifs 0.7.0-alpha2.1

Deux raccourcis DEB, intitulés simplifiés, PWA distincte, zone de notification X11 avec contrôleur de secours, reprise sûre des constructions AppImage. Voir `DISTRIBUTION.md` pour la compilation et les limites de validation. Le moteur documentaire et le format des profils sont inchangés.

## Première utilisation (mode autonome recommandé)

Extraire dans un nouveau dossier, sans écraser une installation existante. Sur Linux :

```sh
./DEMARRAGE_LOCAL.sh --data "$HOME/.local/share/LibreGED-NG-test-v030"
```

Sur Windows : `DEMARRAGE_LOCAL.bat` ; sur macOS : `DEMARRAGE_LOCAL.command` (Python 3 nécessaire, plateformes non testées).

Un profil vierge, sans `--root` ni `--no-browser`, affiche automatiquement l'assistant dans le navigateur. Choisir le mode autonome, une bibliothèque (par exemple `~/LibreGED-Test-v030`, chemin complet affiché dans l'assistant), confirmer le compte et vérifier le récapitulatif. L'assistant liste les dossiers accessibles au processus local et peut créer le dossier choisi. Il ne déplace ni n'écrase les documents existants. Un test de création d'un fichier temporaire vérifie le droit d'écriture. Le compte `admin` est automatiquement reconnu sur le poste local : il n'y a pas de mot de passe LibreGED en mode autonome. Protéger la session et le stockage du système d'exploitation.

Au prochain lancement, utiliser la même commande. L'assistant ne doit plus s'afficher. `Ctrl+C` arrête le moteur. En cas d'échec d'ouverture automatique, l'adresse est indiquée dans la console. L'assistant reste actif tant que le navigateur communique avec lui ; il expire après 30 minutes sans communication. Après validation, il affiche le résultat du démarrage du moteur pendant deux minutes. Ne pas partager le lien de configuration contenant son jeton temporaire.

## Nouveau dans la version 0.6.0

- Lorsque la protection est verrouillée, le bouton ambre « Déverrouiller et sauvegarder » demande le mot de passe dans la fenêtre courante puis lance la sauvegarde chiffrée, sans modifier les réglages. La planification suspendue est signalée. Le déverrouillage seul reste disponible.

- Déverrouillage contextuel de la protection à l’étape 2 de restauration, sans quitter l’assistant ni perdre les choix effectués.

- Accueil simplifié : Sauvegarder maintenant / Restaurer mes documents ; réglages, planification et historique séparés.
- Restauration guidée en trois étapes, dates lisibles, champ de mot de passe réservé au format LGBAK, confirmation intégrée.
- Vérification automatique lors de la restauration et choix automatique d’un nouveau dossier à côté du profil de lancement (ou des données en mode historique). Les chemins personnalisés et la vérification seule sont dans les options avancées.
- Le bouton de sauvegarde utilise les paramètres enregistrés, sans les modifier. Le chiffrement reste verrouillé après redémarrage jusqu’au déverrouillage explicite.
- Les protections et limites de l’alpha5 sont conservées. Voir `GUIDE_SAUVEGARDE.md` et `GUIDE_SAUVEGARDE_EN.md`.

## Nouveau dans la version 0.6.0-alpha5 (historique)

- Deux onglets distincts Sauvegarde et Restauration dans le menu général.
- Restauration Web réservée à l’administrateur, vers un nouveau dossier, depuis l’historique, un chemin serveur ou un fichier importé (4 Gio maximum par transfert Web).
- Vérification des ZIP/LGBAK et activation réversible d’une copie restaurée. L’ancien profil reste intact ; une sauvegarde de sécurité est obligatoire. Le lanceur installé conserve le nouveau profil au prochain démarrage.
- Retour graphique hors ligne au profil précédent, depuis le lanceur Récupération. Le remplacement physique à chemin identique n’est pas proposé.
- Lanceurs graphiques de secours `RECUPERATION.sh`, `RECUPERATION.command` et `RECUPERATION.bat`. Voir les guides de sauvegarde FR/EN pour leur utilisation.

## Nouveau dans la version 0.6.0-alpha3

- Sauvegarde manuelle en ligne depuis le menu général, planification et rotation des archives automatiques vérifiées.
- L’assistant de l’alpha1 est conservé pour les sauvegardes hors ligne et la restauration vers de nouveaux dossiers. Voir `GUIDE_SAUVEGARDE.md`.
- Chiffrement facultatif de l’archive complète en AES-256-GCM (`.lgbak`), avec vérification et restauration dans l’assistant indépendant ; le format ZIP reste disponible.
- Le mot de passe de sauvegarde n’est conservé qu’en mémoire. Après redémarrage, la planification chiffrée attend le déverrouillage de l’administrateur. Aucun retour automatique au ZIP non chiffré.
- Les paramètres et l’historique de planification sont inclus ; une restauration les importe sans réactiver automatiquement les tâches et sans autoriser la suppression des archives d’origine.
- Dépendance facultative pour le chiffrement : `python3-cryptography` sur Debian/Ubuntu/LMDE, ou le paquet Python `cryptography`. Les ZIP classiques n’en ont pas besoin. Voir `GUIDE_SAUVEGARDE.md`, `GUIDE_SAUVEGARDE_EN.md` et `FORMAT_SAUVEGARDE.md`.
- La protection est encore en recette : fichiers temporaires en clair sur le volume temporaire du système, tests Windows/macOS et audit cryptographique indépendants à prévoir.

## Nouveau dans la version 0.5.3

- Companion : cartes et boutons arrondis dessinés dans Tk, sans nouvelle dépendance. Les paramètres proposent des boutons de langue et de thème clair/sombre (appliqués à la prochaine ouverture). Les champs de texte, listes et dialogues de fichiers restent natifs.
- Aucun changement des permissions, de la vérification TLS ou du stockage documentaire. Réinstaller le Companion sur les postes clients.

## Nouveau dans la version 0.5.1

- Fenêtres du Companion modernisées avec le logo LibreGED, actions explicites, confirmations et états distincts ; Tkinter reste le seul environnement graphique nécessaire.
- L’interface du Companion est disponible en français et anglais. Le lancement intégré reprend la langue de LibreGED ; en réseau, la langue suit la préférence du Companion ou celle du système. Les détails d’erreurs renvoyés par le serveur peuvent rester dans leur langue d’origine.
- Le lancement intégré sur la boucle locale HTTP n’affiche plus l’autorisation redondante : le serveur transmet un ticket éphémère au processus qu’il démarre directement. Le lancement par `libreged://` conserve une demande de consentement pour toute bibliothèque non mémorisée.
- Les erreurs réseau, TLS et certificat sont distinguées. Un certificat privé PEM peut être vérifié à l’aide de son empreinte SHA-256 et mémorisé uniquement pour l’adresse HTTPS exacte dans le Companion, sans modifier le système. La chaîne TLS et le nom du serveur restent vérifiés. Ce réglage ne rend pas le certificat automatiquement reconnu par le navigateur.
- Paramètres : retrait des bibliothèques mémorisées et certificats privés, choix de la langue. Réinstaller le Companion sur les postes clients déjà équipés pour disposer de cette version.
- Voir `GUIDE_COMPANION.md` pour les étapes et `companion/LISEZMOI.md` pour l’installation du module facultatif. L’émission et le renouvellement des certificats serveur, les installateurs autonomes et les recettes natives Windows/macOS restent à faire.

## Nouveau dans la version 0.5.0

- Mode autonome installé : ouverture native via le Companion fourni avec LibreGED, sans installer l’association `libreged://`. Python/Tkinter et l’application associée restent nécessaires.
- Mode réseau : lien d’ouverture explicite, téléchargement du Companion et demande d’un nouveau lien en cas d’expiration ; aucune exécution d’application sur le serveur.
- Menu d’actions : ouverture locale et historique des versions. Correction de l’ouverture graphique du Companion et de son en-tête Host lors du retour d’un document.
- Les copies de modification non réintégrées ne sont plus supprimées automatiquement. Les copies de lecture explicitement temporaires restent nettoyées après sept jours.
- Voir `GUIDE_COMPANION.md` pour l’installation, la recette et les limites.

## Correctif 0.4.1

- Le délai fixe de 30 minutes est remplacé par 30 minutes sans communication authentifiée. La page envoie un signal toutes les 20 secondes ; un navigateur suspendu ou fermé peut donc encore laisser expirer la session. En cas d'expiration réelle, relancer le programme et ressaisir la configuration.
- Les erreurs de communication sont explicites en français et anglais. Une erreur de validation ne réinitialise pas les champs. Les mots de passe ne sont pas conservés dans le navigateur après acceptation.
- Après acceptation, l'assistant affiche le démarrage effectif du moteur et un lien vers la bibliothèque, ou signale un échec. Le canal temporaire de suivi reste local et protégé par le ticket. Un port réseau occupé ne doit pas créer de profil.
- Aucun changement des formats de profil, de la base ni des fonctionnalités documentaires. Les certificats HTTPS restent à fournir pour le mode réseau.
- Recette d'intégration : `python3 tests/smoke_first_setup_linux.py` (Linux et OpenSSL). Elle couvre maintenant le parcours réseau depuis un profil vierge, et un port occupé.

## Profils existants et mode avancé

Les profils v0.2.0 sont conservés sans réécriture. Arrêter impérativement l'ancienne instance et sauvegarder le dossier de données et la bibliothèque avant de réutiliser un profil avec la nouvelle version. Ne jamais utiliser un second profil sur les mêmes documents simultanément. `--root` et `--no-browser` permettent une configuration explicite sans assistant :

```sh
./DEMARRAGE_LOCAL.sh --root "$HOME/LibreGED-Test" --data "$HOME/.local/share/LibreGED-NG-test" --no-browser
```

Sans `--data`, le profil installé utilise les emplacements habituels du système : XDG_DATA_HOME (Linux), LOCALAPPDATA (Windows), Library/Application Support (macOS). Le chemin documentaire par défaut est `~/LibreGED-Documents`. `profile.json` conserve le chemin de la bibliothèque et, pour les nouveaux profils créés par l'assistant, le mode de fonctionnement. Une base existante sans profil exige un `--root` explicite.

## Mode réseau avec assistant (expérimental)

Choisir « Sur mon réseau » à la première configuration. Indiquer un nom réseau ou une IPv4 privée, le chemin d'un certificat PEM et de sa clé privée non chiffrée, puis définir le mot de passe `admin` (12 à 256 caractères). Les fichiers TLS doivent rester hors de la bibliothèque documentaire. L'assistant vérifie que la paire TLS peut être chargée ; il ne crée pas de certificat, ne configure pas DNS, le pare-feu, ni la confiance du certificat sur les clients. Utiliser un certificat de confiance correspondant exactement au nom saisi et limiter le réseau au LAN de confiance. Ne pas exposer le port directement sur Internet. Ces prérequis sont destinés aux administrateurs et seront simplifiés dans le chantier sécurité.

Le profil mémorise le mode, le nom réseau, le port, les chemins TLS et un hachage PBKDF2-SHA256 salé (480 000 itérations), jamais le mot de passe en clair. Les fichiers de clé privée ne sont pas copiés. Le moteur exige TLS au redémarrage et n'accepte pas une dérogation HTTP pour ce profil. Le port réseau est fixe (8765 par défaut). Le nom configuré doit être joignable par les clients. Le changement du mot de passe administrateur est disponible dans Mon profil pour un profil réseau géré par l’assistant ; la récupération hors ligne est décrite dans `GUIDE_RESEAU.md`. Le changement de mode reste à développer : ne pas effacer le profil. Conserver une sauvegarde protégée du profil.

## Mode historique / serveur

`DEMARRAGE.sh`, `.bat`, `.command` et `python3 server.py` conservent les chemins historiques `Documents/` et `data/` et les paramètres explicites `--root`, `--data`, `--network`, `--https-cert`, `--https-key`, `--no-browser`. L'authentification réseau historique via `LIBREGED_PASSWORD` ou saisie au démarrage reste compatible (le moteur dérive un hachage en mémoire ; mot de passe de 12 à 256 caractères). L’option `--hostname` permet d’autoriser explicitement un nom DNS. Le mot de passe historique reste géré côté serveur. Un profil créé par l'assistant doit être lancé avec `DEMARRAGE_LOCAL` ou `--installed`. Ne jamais lancer deux moteurs sur le même profil, y compris une ancienne version qui ne respecte pas le nouveau verrou. Garder la base SQLite sur un disque local au moteur. En réseau, un port occupé provoque un refus de démarrer. Ne pas mettre à jour le serveur de production avant recette dédiée.

## Sauvegarde et limites

Avant toute migration, arrêter le moteur historique et sauvegarder le dossier de données complet (profil, base et versions natives), les documents et, si nécessaire, les fichiers TLS dans une sauvegarde protégée. Ne jamais publier ces fichiers. Le nouveau script `sauvegarde.py` sauvegarde hors ligne les documents, la base, les versions natives, la corbeille et le profil. Voir `GUIDE_SAUVEGARDE.md`. Les outils de migration exigent aussi les chemins explicites. Le verrou système libère automatiquement le profil lorsque le processus se termine ; ne pas effacer `.instance.lock`. Il ne protège pas contre une ancienne version ni contre deux profils distincts pointant sur la même bibliothèque.

Le lancement Linux passe par `xdg-open` avec sorties du navigateur isolées de la console. Si ce lanceur est absent, un repli sur le mécanisme Python historique reste possible. L'application utilise les outils complémentaires existants s'ils sont installés (LibreOffice, pdftotext, SANE, img2pdf). La détection ne les installe pas. Les installateurs autonomes, l’obtention et le renouvellement automatiques des certificats, l'audit de sécurité complet et la validation Windows/macOS restent à réaliser. Le Companion est intégré au lancement autonome installé (voir `GUIDE_COMPANION.md`).

## Sécurité réseau v0.4.1

Voir `GUIDE_RESEAU.md` pour le choix du certificat, le diagnostic client, la modification et la récupération du mot de passe administrateur et la recette isolée.

## Tests

- `python3 -m unittest discover -s tests` (tests unittest ; `test_pwa_manifest.py` utilise pytest et Pillow).
- `python3 -m pytest -q tests/test_pwa_manifest.py`.
- `node --test tests/*.cjs`.
- `python3 -m unittest discover -s tests -p test_companion_trust.py` : confiance privée, empreinte, nom et retour de documents en HTTPS réel (OpenSSL).
- `xvfb-run -a python3 tests/smoke_companion_gui_linux.py` et `xvfb-run -a python3 tests/smoke_companion_dialogs_linux.py` : fenêtres Tk réelles avec application bureautique simulée et contrôles de dialogues.
- `python3 tests/smoke_first_setup_linux.py` : essais réels du moteur, HTTP local et HTTPS avec certificat temporaire, Linux et openssl requis. Aucun document réel utilisé, ouverture du navigateur simulée.

Historique de la version précédente : `LISEZMOI.md`.

### Alpha 2 — sauvegardes intégrées

Le menu général administrateur permet de créer des sauvegardes manuelles, planifier une sauvegarde quotidienne, hebdomadaire ou mensuelle, consulter la progression et l’historique. La rotation ne supprime que les archives automatiques vérifiées créées par le profil. Les écritures sont suspendues pendant le travail ; les consultations restent possibles. Restauration hors ligne inchangée. Voir `GUIDE_SAUVEGARDE.md`.

## Integrated recovery and reversible activation (alpha5)

Open **Backup and restore → Restore**. Select a history entry, import a ZIP/LGBAK archive (4 GiB browser upload limit), or enter its absolute path on the server. Enter the archive password if required, verify integrity, and choose a new folder that does not exist and has an existing parent. Use a sufficiently large local disk: the recovered folder contains both `Documents` and `data` (SQLite must not be stored on an SMB/NFS share).

- **Create a new library** restores without changing the active profile.
- **Restore and replace the active library** activates a recovered copy at the same address. This is a logical switch, not an overwrite of the original folders. It requires the installed launcher without an explicit `--root`; network mode must have been configured through the setup wizard. Legacy server launches still support restore without activation.

Close open Companion documents and stop direct NAS writes before confirming. After preparing the restored copy, LibreGED temporarily rejects new requests, drains existing ones, and creates and verifies a safety archive in the current backup directory. It uses the current encryption preference; unlock encrypted backups before switching. There is no silent fallback to plaintext. The safety archive is excluded from automatic rotation. Allow space for the restored copy, safety archive and temporary files.

The candidate is initialized before atomically publishing `active-library.json` in the original **launch profile**. The HTTP(S) listener keeps its address and port; sessions, CSRF tokens and Companion tickets are not reused. Secondary accounts and permissions are restored; the current admin credential and HTTPS/network configuration are retained. The initiating browser reloads; network clients sign in again. Restored backup settings are retained with scheduling disabled. Review the destination and encryption preference before re-enabling scheduling.

On subsequent launches, use the same launcher and original `--data`, without `--root`. Do not move the launch profile or recovered folder. Older versions ignore the selector, so do not downgrade without checking which library will open. The selector is excluded from document archives. A safety-backup, initialization or selector-publication failure before commit leaves the previous library active. A recovered copy may remain; choose a fresh folder to retry.

The Restore tab shows the previous profile and the last safety archive, which can be selected for another recovery. If the engine cannot start after switching, stop it, open `RECUPERATION.sh`, `RECUPERATION.command` or `RECUPERATION.bat`, choose the original launch profile and select **Reactivate previous profile**. The previous database is checked and the selector is changed without deleting files. The next launch restores the previous accounts, passwords and settings. This requires a readable selector and available previous profile. Installed desktop shortcuts remain planned.

Native Windows/macOS tests, physical replacement preserving the exact NAS path, and independent document/data destination selection remain open. Do not use this alpha with a production library.

Server setup: [SERVER.md](SERVER.md) (FR), [SERVER_EN.md](SERVER_EN.md) (EN). Alpha3 includes console and graphical provisioning and a native Windows service candidate.
