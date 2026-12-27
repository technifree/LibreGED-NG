# LibreGED Companion — v0.5.3

Compagnon facultatif d'ouverture native pour LibreGED NG. Il est lancé à la demande
directement par LibreGED en mode autonome installé, ou par le protocole `libreged://` sur un poste client réseau. Il ne démarre aucun service réseau local, n'écoute
aucun port et ne monte pas le partage NAS.

## Fonctions

- Ouvrir une copie locale temporaire sans modifier le document dans la GED.
- Pour un compte administrateur, ouvrir une copie de travail et proposer un retour
  explicite vers le document indexé dans la GED.
- Enregistrer chaque version serveur remplacée dans `data/native-versions/`.
- Restaurer une version précédente depuis l'historique du document.
- Rejeter une modification si le document serveur a changé depuis son ouverture.

## Sécurité

- Les tickets de lancement sont aléatoires, temporaires (90 secondes) et à usage unique.
- Les jetons de téléchargement sont également à usage unique.
- Les autorisations de retour sont limitées à un document, un utilisateur et une durée.
- Le serveur revérifie la session, les droits de lecture et le rôle administrateur.
- En mode réseau, le compagnon refuse HTTP : HTTPS avec certificat reconnu par Python ou vérifié explicitement pour cette bibliothèque obligatoire.
- Les redirections HTTP sont refusées et les proxys système ne sont pas utilisés.
- Aucun mot de passe ni cookie de session n'est transmis au compagnon.
- Les chemins locaux ne sont jamais fournis dans le lien `libreged://`.
- Les extensions ouvertes sont limitées aux formats documentaires courants. Les exécutables, scripts,
  pages HTML, SVG et formats Office macro-enabled non pris en charge restent refusés. Le format `.xlsm`
  est accepté avec un avertissement explicite dans LibreGED puis une seconde confirmation dans le compagnon avant ouverture. Sur Windows, le compagnon ajoute le flux
  `Zone.Identifier` (ZoneId=3) afin d'aider Office à afficher le classeur en Affichage protégé lorsque
  la configuration locale le permet. Ce marquage ne remplace pas les paramètres de sécurité d'Office.
- Les fichiers de travail sont conservés dans un répertoire privé de l'utilisateur.
- Seules les copies ouvertes en mode lecture, marquées comme temporaires, sont nettoyées opportunément après sept jours. Les copies de travail en modification (y compris les conflits) restent récupérables jusqu’à suppression explicite.
- Les versions précédentes sont stockées hors de la bibliothèque documentaire, dans le dossier
  de données LibreGED protégé par les permissions du compte de service.

La modification d'un document existant est réservée à l'administrateur dans cette première
version : les rôles Lecteur et Contributeur actuels ne donnent pas de droit de remplacement.

## Prérequis de cette version expérimentale

Le compagnon est fourni sous forme de source Python et d'installateurs d'association du protocole.
Il nécessite Python 3.10 ou plus récent avec Tkinter. Les exécutables autonomes signés et
notarés ne sont pas encore fournis : les scripts Windows et macOS doivent donc être validés
sur les systèmes concernés avant une diffusion familiale générale.

### Linux (LMDE, Linux Mint, Ubuntu)

Sur Debian/LMDE/Ubuntu, si Tkinter manque :

```bash
sudo apt install python3-tk
```

Puis, depuis le dossier `companion/` extrait de l'archive :

```bash
chmod +x install-linux.sh
./install-linux.sh
```

Désinstallation :

```bash
./uninstall-linux.sh
```

L'installation est limitée à l'utilisateur courant (`~/.local`). Aucun `sudo` n'est utilisé
par le script d'installation.

### Windows 10/11

Prérequis : Python 3 avec Tcl/Tk disponible.

Ouvrir PowerShell dans le dossier `companion/`, puis :

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install-windows.ps1
```

Désinstallation :

```powershell
.\uninstall-windows.ps1
```

L'association du protocole est inscrite dans `HKCU` : aucun droit administrateur n'est demandé.
L'installateur PowerShell n'est pas signé dans cette version expérimentale.

### macOS

Prérequis : Python 3 avec Tkinter disponible.

Dans Terminal, depuis le dossier `companion/` :

```bash
chmod +x install-macos.command
./install-macos.command
```

Désinstallation :

```bash
./uninstall-macos.command
```

Le script installe l'application dans `~/Applications`, pour l'utilisateur courant.
L'application n'est pas signée ni notarisée dans cette version expérimentale : macOS peut
demander une autorisation explicite via clic droit > Ouvrir.

## Utilisation

1. En mode autonome avec `DEMARRAGE_LOCAL`, le compagnon est intégré et ne nécessite aucune installation séparée (Python et Tkinter restent nécessaires). En réseau, installer le compagnon sur le poste client uniquement si cette fonction est souhaitée.
2. Ouvrir LibreGED NG avec une connexion HTTPS de confiance (ou en mode autonome sur `localhost`).
3. Sélectionner un document pris en charge.
4. Cliquer sur l'icône « Ouvrir dans l'application native ».
5. Choisir (en réseau, cliquer ensuite sur « Ouvrir le document maintenant » et autoriser le navigateur à lancer le compagnon) :
   - **Ouvrir une copie locale** : l'original serveur reste inchangé.
   - **Modifier le document dans la GED** : disponible uniquement pour l'administrateur.
6. En réseau, confirmer l’origine d’une bibliothèque non mémorisée (consentement ponctuel ou mémorisé). Le lancement intégré HTTP local ne demande pas cette confirmation. Le lien est à usage unique et valable 90 secondes ; en cas d’expiration demander un nouveau lien.
7. En mode modification, enregistrer d'abord le fichier dans l'application native, puis cliquer
   sur « Enregistrer les modifications dans la GED » dans la fenêtre du compagnon.

Si le serveur détecte une modification concurrente, il refuse le remplacement. La copie locale
est conservée afin de permettre une comparaison manuelle. Si une modification locale n’a pas été réintégrée, la fermeture conserve le fichier de travail après confirmation. Ne fermez pas le compagnon avant d’avoir enregistré le fichier dans l’application native.

## Certificats privés et paramètres

Si une erreur de certificat est affichée, choisir « Configurer… ». Demander à l’administrateur son certificat **public** PEM (un seul certificat, jamais la clé privée) et son empreinte SHA-256 par un canal de confiance distinct. L’administrateur obtient celle-ci avec `openssl x509 -in cert.pem -noout -fingerprint -sha256` sur le serveur. Saisir la valeur après `=` dans la fenêtre. La vérification contrôle le certificat, son empreinte, la chaîne de confiance, le nom du serveur et le protocole LibreGED. Si elle réussit, le certificat est enregistré pour cette adresse HTTPS exacte uniquement. Revenir dans le navigateur et demander un nouveau lien de document.

Le bouton « Paramètres » permet de retirer une bibliothèque mémorisée avec son éventuel certificat, de configurer un certificat ou de choisir la langue FR/EN pour la prochaine ouverture. Lancer aussi `python3 companion.py --settings` depuis ce dossier. Le module Linux installé propose `~/.local/bin/libreged-companion --settings`.

En mode autonome intégré, le compagnon reprend la langue de LibreGED. En mode réseau, la préférence du compagnon ou la langue du système est utilisée. Les détails d’erreurs du serveur et les dialogues système peuvent rester dans leur langue d’origine.

## Limites connues de la version 0.5.3

- L'intégration graphique du compagnon est basée sur Tkinter.
- Les scripts d'installation Linux sont ciblés et testables sur Debian/LMDE/Ubuntu. Les scripts
  Windows et macOS sont fournis, mais doivent être testés sur de vraies machines avant diffusion.
- Les certificats privés doivent être reconnus par Python ou configurés explicitement dans le Companion. Ne jamais désactiver la vérification TLS. La confiance du navigateur reste distincte.
- Les classeurs `.xlsm` peuvent contenir des macros : leur ouverture reste soumise aux paramètres de sécurité de l’application locale. LibreGED ne les inspecte pas et ne les active jamais.
- La sauvegarde des versions précédentes consomme de l'espace dans le dossier de données.
- Les versions précédentes ne sont pas automatiquement supprimées : l'administrateur doit
  gérer leur conservation et les sauvegardes du dossier de données.

## Désinstallation complète

La désinstallation retire le programme et l'association `libreged://`. L'utilisateur peut
choisir séparément de supprimer la liste des serveurs approuvés et les copies temporaires.
Les versions précédentes enregistrées sur le serveur ne sont pas supprimées par la
désinstallation du compagnon.

## Quick start (English)

In local installed mode, LibreGED already includes the Companion. In network mode, install it on the client computer using the script for its operating system. Python 3 and Tk are still required. Select a document in LibreGED, choose **Open a local copy** or **Edit the GED document**, then open the link from the browser. After editing and saving in your usual application, confirm **Save changes in LibreGED** in the Companion. The server checks for conflicts and retains the previous version.

A public, trusted HTTPS certificate needs no extra Companion certificate setup. For a private certificate, use **Configure…** in the certificate error dialog, select a single public PEM certificate and enter its SHA-256 fingerprint obtained separately from your administrator. Never share the server private key. The certificate is scoped to the exact library address; browser trust is separate. Request a new document link after setup.

Open **Settings** to choose French or English, remove remembered libraries or configure a certificate. Settings take effect for the next opening. Run `python3 companion.py --settings` if needed. Windows/macOS native installation and automatic server certificate management remain unvalidated or unfinished.
