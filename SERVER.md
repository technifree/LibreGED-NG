# LibreGED NG 1.0.0 : Server Linux (candidat technique)

> 1.0.0 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

Ce jalon ne remplace pas l'installation de production. Il ajoute un mode de démarrage dédié, sans navigateur et sans saisie au démarrage, à l'exécutable commun. Les commandes ci-dessous sont réservées à un serveur de recette. L’assistant de création de profil et l’export launchd sont inclus ; le service Windows natif est ajouté en alpha3 (recette requise). Aucun port n'est ouvert par le constructeur et aucune unité n'est installée automatiquement.

## Préparer une bibliothèque de recette

Utiliser un compte système non privilégié dédié ou, pour une première recette, votre compte ordinaire. Les fichiers de programme doivent être à un emplacement stable. La base SQLite et le profil doivent se trouver sur un volume local ; seuls les documents peuvent résider sur un NAS. Préparer un dossier de données vide et un dossier de documents de test. Ne pas utiliser un profil Desktop, Portable, ou la bibliothèque de production. Conserver les clés TLS hors des documents, protégées par les permissions du système.

Depuis les sources (Python et dépendances déjà présents pour le développeur) :

```sh
python3 libreged_launcher.py --server-config prepare \
  --data "$HOME/LibreGED-Server-Test/Data" \
  --root "$HOME/LibreGED-Server-Test/Documents" \
  --hostname ged.votre-domaine.example --port 8772 \
  --cert /CHEMIN/certificat.pem --key /CHEMIN/cle.pem
```

Créer au préalable le dossier Documents. Remplacer le nom DNS et les chemins PEM par les vrais paramètres. Le mot de passe administrateur (12 à 256 caractères) est demandé deux fois sans écho ; seul son hachage est stocké. Le certificat doit couvrir le nom exact et être reconnu par les clients. La vérification locale de la paire ne garantit ni la confiance ni la validité du nom côté client. Aucun certificat n'est émis ou renouvelé automatiquement.

Avec le binaire autonome, remplacer `python3 libreged_launcher.py` par le chemin absolu de `LibreGED-NG`. Ne pas utiliser un paquet portable marqué.

## Vérifier et démarrer

```sh
python3 libreged_launcher.py --server-config check --data "$HOME/LibreGED-Server-Test/Data"
python3 libreged_launcher.py --server-service --data "$HOME/LibreGED-Server-Test/Data"
```

Le mode service refuse les profils non configurés ou locaux et toute option susceptible d'affaiblir HTTPS. Il ne crée pas de bibliothèque par défaut. Il conserve le port et les identifiants du profil. Le navigateur n'est pas ouvert. Vérifier depuis un client avec `https://NOM:8772/` et un certificat de confiance ; ne pas ignorer les erreurs TLS. Arrêter avec Ctrl+C avant d'installer l'unité.

## Générer l'unité systemd de recette

Exécuter en tant que compte non-root prévu pour la recette ; conserver le code et son interpréteur au même emplacement. Si les documents sont sur un NAS, déclarer le vrai point de montage via `--mount-point /mnt/nas-ged` ; le moteur refusera de démarrer si le montage n'est pas présent ou si la bibliothèque est hors de ce point de montage. Préparer le montage persistant au niveau du système, avant le démarrage du service. Depuis alpha4, le contrôle intervient avant les requêtes API, pendant l’indexation et avant publication des sauvegardes. Une perte ou modification détectée verrouille ces opérations jusqu’au redémarrage du service après vérification du montage.

```sh
python3 libreged_launcher.py --server-config systemd \
  --data "$HOME/LibreGED-Server-Test/Data" --user "$(id -un)" \
  > "$HOME/libreged-ng-test.service"
cat "$HOME/libreged-ng-test.service"
sudo systemd-analyze verify "$HOME/libreged-ng-test.service"
```

Vérifier User et ExecStart, ainsi que l'accès du compte à la clé TLS, aux données et aux documents. N'utiliser qu'un nom d'unité de recette distinct. Si l'unité existe déjà, ne pas l'écraser sans examen. Après vérification :

```sh
sudo install -m 0644 "$HOME/libreged-ng-test.service" /etc/systemd/system/libreged-ng-test.service
sudo systemctl daemon-reload
sudo systemctl start libreged-ng-test.service
sudo systemctl status libreged-ng-test.service --no-pager
sudo journalctl -u libreged-ng-test.service -n 40 --no-pager
```

Après validation uniquement, `sudo systemctl enable libreged-ng-test.service` active le démarrage automatique. Pour arrêter la recette : `sudo systemctl disable --now libreged-ng-test.service`. Ne supprimer ni profil ni documents. Ne pas ouvrir le port sur Internet ; limiter le pare-feu au LAN de confiance. La sauvegarde chiffrée automatique requiert toujours un déverrouillage après redémarrage, sans repli en clair.

## English summary

This technical preview adds a headless HTTPS-only service entry point, offline profile validation and a non-root systemd unit generator. Use an isolated test profile, an existing trusted certificate and a locally stored SQLite database. Only documents may reside on NAS. The optional Linux mount guard rejects startup when the specified mount is absent. The commands above are for a developer/admin test, not a finished graphical installer. Native Windows service and macOS launchd lifecycle CI are added in alpha3; certificate provisioning, unattended encrypted backups and physical validation remain outstanding.

## Assistant alpha2 (sans interface graphique ou graphique)

Après installation du DEB, sous le compte non privilégié qui exécutera le service :

```sh
libreged-server interactive --lang fr
libreged-server check --data /CHEMIN/Data
```

Sur un bureau, `libreged-server gui --lang fr` ouvre le formulaire. Les deux méthodes créent uniquement un profil neuf. Le certificat doit déjà exister, être en cours de validité et couvrir le nom DNS/IP dans son SAN. La confiance de la chaîne doit être vérifiée depuis les clients. Aucun secret ne doit figurer dans les arguments. Pour automatiser, utiliser `prepare` avec les paramètres ci-dessus et `--password-stdin`, en alimentant stdin depuis un gestionnaire de secrets (pas de mot de passe dans l'historique shell).

Pour le DEB, remplacer dans les commandes précédentes `python3 libreged_launcher.py --server-config` par `libreged-server`. L'unité générée doit être inspectée avant installation. Utiliser uniquement le programme installé à un emplacement administré. Pour l'administration, utiliser `systemctl start/stop/restart/status libreged-ng-test.service` et `journalctl -u libreged-ng-test.service`. Ne pas supprimer le profil lors de la désinstallation.

## Windows et macOS (candidats)

Sous Windows, utiliser PowerShell et le chemin absolu de `LibreGED-NG.exe` (exécutable console du paquet) suivi de `--server-config interactive --lang fr`, puis `--server-config check --data C:\CHEMIN\Data`. Lancer `--server-service --data C:\CHEMIN\Data` en premier plan sous le compte dédié. Le service SCM Windows est disponible en alpha3 via la procédure dédiée ci-dessous ; ne pas enregistrer directement le mode premier plan avec sc.exe. Pour un NAS, utiliser un chemin UNC et vérifier les droits du compte de service ; les lecteurs mappés d'une session ne sont pas garantis.

Sur macOS, depuis Terminal, utiliser `/Applications/LibreGED\ NG.app/Contents/MacOS/LibreGED-NG --server-config interactive --lang fr`. La commande `--server-config launchd --data /CHEMIN/Data --user COMPTE` exporte un plist à examiner. Un administrateur devra installer ce plist dans `/Library/LaunchDaemons` avec propriétaire root:wheel et mode 0644, après avoir vérifié que le programme est installé dans un emplacement administré et que le compte non-root a les droits nécessaires. Le cycle de vie launchd a passé la CI ; la recette sur une machine réelle reste à faire. Ne pas utiliser un LaunchAgent pour un démarrage sans session. Ne pas activer un service non testé sur la bibliothèque de production.

## Alpha3 : service Windows natif (candidat, recette CI requise)

Windows Server x64, Windows 10/11 x64 : utiliser PowerShell, sans dépendance au bureau pour le moteur. Le programme de service doit être installé **séparément** du Desktop dans `C:\Program Files\LibreGED NG Server` (utiliser le vrai `$env:ProgramFiles`), avec ACL héritées de Program Files, modifiables uniquement par administrateurs et SYSTEM. Le paquet Desktop par utilisateur et le paquet portable ne doivent jamais servir de programme de service. Cette alpha ne fournit pas encore d'installateur Server distinct : l'administrateur doit extraire le ZIP `*-windows-x64-server.zip` fourni par la CI dans ce dossier (ou copier le **bundle complet** `dist/LibreGED-NG` produit par `python packaging/build.py` depuis un environnement de compilation fiable), sans marqueur portable. Ne pas copier un exécutable seul. Vérifier les ACL et l'absence de jonctions non maîtrisées. Ne pas exécuter ces instructions sur une bibliothèque existante.

Créer un répertoire de recette local, par exemple `C:\ProgramData\LibreGED-NG-Server-Test`, avec ACL restrictives (administrateurs, SYSTEM, compte du service seulement). Créer `Documents` dedans et placer le certificat et la clé hors de Documents. La base SQLite reste locale. Le service utilise `NT AUTHORITY\LocalService` par défaut, pas LocalSystem. Accorder à ce compte lecture/exécution sur le programme, lecture sur la clé TLS, modification sur les données et les documents de recette ; ne pas accorder d'accès aux autres utilisateurs. Vérifier les ACL effectivement héritées de tous les enfants et la confidentialité de la clé. Pour un NAS SMB authentifié, LocalService n'est généralement pas adapté : utiliser un compte de service non administrateur autorisé sur le partage UNC et sur le stockage local, via les propriétés du service Windows (onglet Connexion). Ne pas mettre le mot de passe de ce compte dans une commande. Les lecteurs mappés de la session utilisateur ne sont pas un stockage de service fiable.

Depuis PowerShell administrateur, après préparation des dossiers et du certificat :

```powershell
$exe = Join-Path $env:ProgramFiles 'LibreGED NG Server\LibreGED-NG.exe'
$data = Join-Path $env:ProgramData 'LibreGED-NG-Server-Test\Data'
& $exe --server-config interactive --lang fr
# Renseigner le chemin $data ci-dessus dans l'assistant, puis vérifier :
& $exe --server-config check --data $data
& $exe --windows-service-admin install --data $data
& $exe --windows-service-admin start
& $exe --windows-service-admin status
```

L'installation crée uniquement `LibreGEDNGServer`, refuse d'écraser un service existant et choisit un démarrage manuel. Vérifier les journaux du profil et les événements Application Windows, le compte de service, puis l'accès HTTPS depuis un client avec certificat de confiance. L'état SCM Running ne suffit pas à démontrer que l'indexation et HTTPS sont prêts. Après recette :

```powershell
& $exe --windows-service-admin restart
& $exe --windows-service-admin enable
# Pour retirer le service, sans effacer la bibliothèque :
& $exe --windows-service-admin disable
& $exe --windows-service-admin stop
& $exe --windows-service-admin remove
```

Le mode `--windows-service` est réservé au SCM ; pour un lancement interactif utiliser `--server-service --data ...`. L'option `gui` reste facultative, la configuration en console et `prepare --password-stdin` restent disponibles. Le service n'ouvre pas le pare-feu, n'émet pas de certificat, et ne désactive pas TLS. Les sauvegardes chiffrées nécessitent toujours un déverrouillage après redémarrage.

## Alpha3 : recette macOS LaunchDaemon

Le mode `launchd` de l'alpha2 reste disponible sur Intel et Apple Silicon. Utiliser une application non portable installée dans `/Applications`, protégée contre les modifications non administratives, et un compte dédié non-root. Générer le plist depuis le binaire, avec le profil de recette configuré et vérifié :

```sh
EXE='/Applications/LibreGED NG.app/Contents/MacOS/LibreGED-NG'
"$EXE" --server-config launchd --data /CHEMIN/RECETTE/Data --user COMPTE > "$HOME/libreged-ng-test.plist"
plutil -lint "$HOME/libreged-ng-test.plist"
```

Inspecter `ProgramArguments`, `UserName` et `Label`. Si le service ou le fichier existe déjà, arrêter la procédure. Après vérification :

```sh
sudo install -o root -g wheel -m 0644 "$HOME/libreged-ng-test.plist" /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist
sudo launchctl bootstrap system /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist
sudo launchctl print system/org.technifree.libreged-ng.server
```

Vérifier HTTPS et les journaux du profil. Le LaunchDaemon est configuré pour démarrer au chargement ; retirer le service après la recette avec `sudo launchctl bootout system/org.technifree.libreged-ng.server`, attendre l'arrêt propre, puis supprimer uniquement le plist de recette (pas les données). Pour redémarrer, décharger puis recharger après libération du profil. Ne pas employer `kickstart -k` pour un arrêt propre. Une recette CI native est désormais prévue sur les deux architectures ; elle ne remplace pas un essai sur une machine réelle. Les montages NAS doivent être disponibles au niveau système et accessibles au compte du service ; la garde de montage automatique reste spécifique à Linux.


## Protection du NAS pendant l’exécution (alpha4)

Sous Linux, déclarer `--mount-point` lors de la génération du service (ou `--server-mount` au démarrage direct). Si LibreGED détecte un montage absent ou une identité de montage/bibliothèque différente, les requêtes API documentaires sont refusées (HTTP 503), les indexations ne purgent pas les anciennes entrées et les sauvegardes en cours sont refusées avant publication lorsqu’une anomalie est détectée. Vérifier le montage réel puis redémarrer le service. Ne pas redémarrer sur un autre partage par erreur. La bascule automatique vers une bibliothèque restaurée est désactivée pour ces profils : restaurer dans un dossier distinct et procéder à une migration contrôlée hors ligne. Les parcours incomplets conservent les entrées absentes de l’index sur tous les systèmes.

Cette protection à la demande ne constitue pas un moniteur indépendant : un montage CIFS/NFS bloqué peut bloquer les appels système, et une coupure entre deux contrôles peut ne pas être détectée. La protection de montage pendant l’exécution est Linux uniquement ; le contrôle UNC/macOS et la validation sur un véritable NAS restent ouverts. Le déverrouillage autonome des sauvegardes chiffrées et l’émission automatique de certificats ne sont pas inclus dans cette révision.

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
