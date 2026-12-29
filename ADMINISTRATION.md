# LibreGED NG 1.0.1 — Administration

[English](ADMINISTRATION_EN.md) · [Accueil](README.md) · [Installation](INSTALLATION.md) · [Utilisation](GUIDE_UTILISATEUR.md)

## 1. Choisir le mode de fonctionnement

Pour un seul poste, le mode autonome suffit. Pour plusieurs utilisateurs, installez un seul moteur LibreGED sur un ordinateur ou serveur qui reste disponible, et donnez à chacun son URL HTTPS et un compte personnel. Le NAS peut héberger les documents ; il n'a pas besoin de faire tourner LibreGED lui-même. La base SQLite et le profil doivent rester sur un disque local au moteur, jamais sur SMB/NFS. Un NAS sans environnement compatible ne peut pas exécuter directement le paquet DEB.

```text
Postes clients / téléphones / tablettes
               | HTTPS (réseau privé)
        Serveur LibreGED NG
          |              |
   Profil + SQLite    Documents
   (disque local)     (local ou NAS)
```

Les procédures suivantes sont destinées à l'administrateur du serveur. Commencez avec un profil et des documents de test, distincts de toute installation existante.

## 2. Préparer un accès réseau sécurisé

- Choisissez un compte système non privilégié, un dossier de données local, un dossier Documents et une destination de sauvegarde distincte. Vérifiez lecture/écriture et permissions du compte de service.
- Configurez un nom DNS résolu par les appareils clients et un certificat PEM valide pour ce nom, avec chaîne et clé privée correspondante. Conservez la clé hors des documents, protégée. LibreGED ne délivre ni ne renouvelle automatiquement les certificats.
- Préférez un certificat reconnu par tous les clients ; une autorité privée exige de configurer leur confiance. Une exception navigateur ne suffit pas pour Companion.
- Limitez le port configuré au LAN de confiance dans le pare-feu. Ne créez aucune redirection Internet. Le mode réseau géré exige HTTPS.

## 3. Installer un serveur Linux (DEB et systemd)

Installez le DEB selon le [guide d'installation](INSTALLATION.md). Connectez-vous sous le compte non-root qui exécutera LibreGED. Préparez un dossier de documents de test accessible à ce compte. Les chemins ci-dessous sont des exemples à adapter.

```sh
DATA="$HOME/LibreGED-Server-Test/Data"
libreged-server interactive --lang fr
# Choisir le chemin DATA ci-dessus dans l'assistant,
# les documents, le nom réseau, le port, le certificat et la clé.
libreged-server check --data "$DATA"
```

Sur un bureau, `libreged-server gui --lang fr` permet aussi de créer un profil neuf. Choisissez un mot de passe admin de 12 caractères minimum. N'inscrivez aucun secret dans une commande.

Générez une unité systemd, sans encore l'installer :

```sh
UNIT="$HOME/libreged-ng-test.service"
libreged-server systemd --data "$DATA" --user "$(id -un)" > "$UNIT"
cat "$UNIT"
sudo systemd-analyze verify "$UNIT"
```

Pour un NAS monté sur le serveur, ajoutez `--mount-point /mnt/nas-ged` à la commande de génération (remplacez le chemin par le montage réel). Configurez son montage persistant au niveau système. Vérifiez User, ExecStart et les droits d'accès. Le service doit refuser le démarrage sans montage requis. Ne remplacez pas une unité existante.

Après contrôle, et uniquement si le nom n'est pas déjà utilisé :

```sh
sudo install -m 0644 "$UNIT" /etc/systemd/system/libreged-ng-test.service
sudo systemctl daemon-reload
sudo systemctl start libreged-ng-test.service
sudo systemctl status libreged-ng-test.service --no-pager
sudo journalctl -u libreged-ng-test.service -n 40 --no-pager
```

Depuis un autre appareil du LAN, ouvrez `https://VOTRE-NOM:PORT/` (port choisi dans l'assistant), vérifiez la confiance TLS, connectez-vous comme `admin` et essayez la bibliothèque de test. Ensuite seulement, activez le démarrage automatique :

```sh
sudo systemctl enable libreged-ng-test.service
```

Commandes courantes : `sudo systemctl stop libreged-ng-test.service`, `sudo systemctl restart libreged-ng-test.service`, `sudo systemctl disable --now libreged-ng-test.service`. Utilisez le vrai nom de l'unité si vous avez choisi un autre nom. L'installation du DEB seule ne crée ni n'active le service.

## 4. Installer un serveur Windows (ZIP Server)

Procédure avancée, à tester sur Windows x64 compatible ; le ZIP Server est distinct de l'installateur Desktop. Installez le [redistribuable Visual C++ x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/) si nécessaire.

Extrayez le bundle complet sous `C:\Program Files\LibreGED NG Server`, sans marqueur portable. Restreignez les modifications du programme à SYSTEM et aux administrateurs. Préparez `C:\ProgramData\LibreGED-NG-Server-Test` avec ACL restrictives, un dossier Documents et les clés TLS hors des documents. Le service utilise `NT AUTHORITY\LocalService` par défaut : donnez-lui lecture/exécution sur le programme, lecture sur la clé TLS, modification sur les données et documents. Pour SMB authentifié, utilisez un compte de service non administrateur autorisé, configuré dans Services Windows, et un chemin UNC, pas un lecteur mappé. Vérifiez les permissions avant de continuer.

Dans PowerShell administrateur :

```powershell
$exe = Join-Path $env:ProgramFiles 'LibreGED NG Server\LibreGED-NG.exe'
$data = Join-Path $env:ProgramData 'LibreGED-NG-Server-Test\Data'
& $exe --server-config interactive --lang fr
# Renseigner le chemin $data et les paramètres de test dans l'assistant.
& $exe --server-config check --data $data
& $exe --windows-service-admin install --data $data
& $exe --windows-service-admin start
& $exe --windows-service-admin status
```

Le service fixe `LibreGEDNGServer` est créé en démarrage manuel. Il refuse un service déjà existant. Vérifiez compte, journaux et HTTPS depuis un client ; après validation, `& $exe --windows-service-admin enable` active le démarrage automatique. Les commandes `restart`, `stop`, `disable`, `remove` gèrent le service ; arrêtez-le avant retrait. Le retrait conserve les données. Ne déclarez pas le moteur de premier plan directement avec sc.exe.

## 5. Serveur macOS Intel (avancé)

Le cycle launchd dispose de tests CI, mais la recette physique reste à faire. Utilisez l'application non portable installée dans `/Applications`, protégée contre les modifications non administratives. Préparez un compte de service non-root et ses droits, configurez un profil de test et vérifiez-le :

```sh
EXE='/Applications/LibreGED NG.app/Contents/MacOS/LibreGED-NG'
"$EXE" --server-config interactive --lang fr
"$EXE" --server-config check --data /CHEMIN/RECETTE/Data
"$EXE" --server-config launchd --data /CHEMIN/RECETTE/Data --user COMPTE > "$HOME/libreged-ng-test.plist"
plutil -lint "$HOME/libreged-ng-test.plist"
```

Remplacez les chemins et COMPTE par vos valeurs. Inspectez ProgramArguments, UserName et Label. Si le service ou le plist existe déjà, ne l'écrasez pas. Après contrôle :

```sh
sudo install -o root -g wheel -m 0644 "$HOME/libreged-ng-test.plist" /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist
sudo launchctl bootstrap system /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist
sudo launchctl print system/org.technifree.libreged-ng.server
```

Vérifiez HTTPS et les journaux. Pour arrêter, utilisez `sudo launchctl bootout system/org.technifree.libreged-ng.server` ; attendez l'arrêt propre avant de recharger ou retirer uniquement le plist de test. Ne forcez pas le redémarrage avec `kickstart -k`. Les montages NAS doivent être système ; la garde automatique du montage est spécifique à Linux.

## 6. Gérer les comptes et les accès

Connectez-vous comme admin. Dans le menu général, ouvrez les comptes et accès. Créez des comptes distincts, choisissez lecteur (consultation) ou contributeur (actions autorisées), puis attribuez les accès aux dossiers. Testez chaque rôle avec un compte secondaire avant de confier de vrais documents. Ne partagez pas le compte admin. Utilisez des mots de passe uniques ; pour le profil réseau géré, le mot de passe administrateur est modifiable dans Mon profil (ancien mot de passe requis, minimum 12 caractères). Les sessions concernées sont révoquées. Désactivez les comptes inutilisés. Aucun SMTP n'est nécessaire.

En cas de mot de passe admin perdu, utilisez la procédure locale de récupération du [guide réseau](GUIDE_RESEAU.md), adaptée au profil et au mode de lancement ; ne supprimez pas la base de données. Le guide historique décrit une commande depuis les sources, pas un raccourci de récupération de mot de passe confirmé pour tous les binaires.

## 7. Sauvegardes et restauration

Dans Sauvegarde et restauration (admin), choisissez une destination distincte du profil et des documents, accessible au serveur. En réseau, il s'agit d'un chemin serveur, pas du client.

| Format | Protection |
|---|---|
| ZIP | Intégrité contrôlée, documents non chiffrés |
| LGBAK | Archive chiffrée AES-256-GCM, phrase de passe distincte, 12 caractères minimum |

Choisissez la protection dans Paramètres de sauvegarde, enregistrez, puis Sauvegarder maintenant. Gardez une copie indépendante, idéalement hors du serveur, et conservez la phrase de passe séparément : elle n'est pas récupérable. Pour une planification, choisissez fréquence, heure et rétention ; le moteur doit fonctionner à l'heure prévue. Après chaque redémarrage, déverrouillez manuellement les sauvegardes chiffrées : aucun repli silencieux en ZIP clair. Vérifiez les archives et leur date.

Pour restaurer, choisissez Restaurer mes documents puis une sauvegarde. Sélectionnez **Créer une copie indépendante** pour le premier essai. Utilisez un dossier neuf, suffisamment spacieux, avec SQLite sur disque local. Vérifiez les documents, tags, corbeille et versions. N'effacez pas l'original. L'activation d'une restauration dépend du profil ; elle est désactivée pour les profils NAS gardés. Dans ce cas, restaurez séparément puis planifiez une migration hors ligne. Fermez Companion et stoppez les écritures externes avant tout basculement. Les sessions sont invalidées ; vérifiez les comptes, le chiffrement, la destination et réactivez la planification si nécessaire.

Si le moteur ne démarre plus, arrêtez-le complètement et utilisez l'assistant de récupération fourni par l'édition (par exemple le raccourci Récupération du DEB ou de Windows). Voir le [guide détaillé des sauvegardes](GUIDE_SAUVEGARDE.md) pour les formats et limites ; ses commandes depuis les sources sont réservées aux installations de développement.

## 8. Exploitation et incidents

- NAS absent : arrêter les opérations, vérifier le montage et sa bibliothèque, redémarrer le service après rétablissement. Ne jamais réindexer un dossier vide de substitution. La garde Linux contrôle certaines opérations, pas en continu ; un appel bloqué au système de fichiers peut rester bloqué.
- Certificat expiré : renouveler en dehors de LibreGED, protéger la clé et redémarrer le service. Vérifier la confiance depuis les clients.
- Connexion impossible : vérifier service, DNS, port, pare-feu, nom du certificat et chaîne de confiance. Un service affiché actif ne garantit pas que HTTPS soit prêt.
- Mise à jour : sauvegarder et tester la restauration, arrêter service et Companion, remplacer le programme uniquement, redémarrer avec le même profil et vérifier accès et journaux.

Les journaux (`libreged.log` dans les données, journal systemd ou événements Windows) peuvent contenir des informations privées. Ne les publiez pas sans les expurger. Voir [Sécurité](SECURITY.md) et [référence serveur](SERVER.md). Les validations CI ne constituent pas un audit indépendant de sécurité.
