# LibreGED NG 0.8.0-alpha1 : Server Linux (candidat technique)

Ce jalon ne remplace pas l'installation de production. Il ajoute un mode de démarrage dédié, sans navigateur et sans saisie au démarrage, à l'exécutable commun. Les commandes ci-dessous sont réservées à un serveur de recette. Le futur assistant graphique, le service Windows et launchd ne sont pas inclus. Aucun port n'est ouvert par le constructeur et aucune unité n'est installée automatiquement.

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

Exécuter en tant que compte non-root prévu pour la recette ; conserver le code et son interpréteur au même emplacement. Si les documents sont sur un NAS, déclarer le vrai point de montage via `--mount-point /mnt/nas-ged` ; le moteur refusera de démarrer si le montage n'est pas présent ou si la bibliothèque est hors de ce point de montage. Préparer le montage persistant au niveau du système, avant le démarrage du service. Ce contrôle ne surveille pas la disponibilité du NAS pendant l'exécution.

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

This technical preview adds a headless HTTPS-only service entry point, offline profile validation and a non-root systemd unit generator. Use an isolated test profile, an existing trusted certificate and a locally stored SQLite database. Only documents may reside on NAS. The optional Linux mount guard rejects startup when the specified mount is absent. The commands above are for a developer/admin test, not a finished graphical installer. Windows services, macOS launchd, certificate provisioning, unattended encrypted backups and real service lifecycle tests remain outstanding.
