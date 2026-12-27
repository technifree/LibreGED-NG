# LibreGED NG 0.5.3 — Ouvrir et modifier ses documents

## À quoi sert le Companion ?

Il ouvre le document choisi dans le logiciel installé sur votre ordinateur (LibreOffice, Excel, lecteur PDF…). LibreGED ne donne jamais au navigateur un accès direct à la bibliothèque du serveur. Le Companion reçoit une copie temporaire et n'ouvre aucun port réseau.

**Ouvrir une copie locale** ne modifie jamais l'original. **Modifier le document dans la GED** crée une copie de travail et permet de renvoyer les modifications après validation explicite. La version précédente est conservée. Si une autre personne a déjà modifié le document, LibreGED refuse de l'écraser. Le remplacement et la restauration sont actuellement réservés à l'administrateur.

## Sur votre ordinateur (mode autonome)

Avec le lanceur `DEMARRAGE_LOCAL` et Python/Tkinter disponibles, vous n'avez pas à installer le Companion séparément. Sélectionnez un document, puis le bouton d'ouverture native ou le menu d'actions « Ouvrir dans une application locale… ». Choisissez la copie ou la modification. Une fenêtre LibreGED s'ouvre en plus du logiciel habituel. Le lancement intégré sur la boucle locale HTTP ne demande plus d’autorisation supplémentaire. Les lancements externes par le protocole `libreged://` restent soumis à une autorisation.

Sous Linux, si Tkinter manque, installez `python3-tk` avec le gestionnaire de paquets de votre distribution. LibreOffice ou une autre application associée doit être installé. Les scripts restent des lanceurs de développement : un installateur autonome n'est pas encore fourni. Le lancement intégré n'est pas activé dans le mode historique ni avec `--no-browser`.

## Depuis un autre ordinateur (mode réseau)

Le Companion doit être installé **sur le poste depuis lequel vous souhaitez ouvrir le fichier**, pas sur le NAS. Si vous ne faites que consulter, importer ou télécharger des fichiers, il est inutile.

Dans LibreGED, choisissez l'ouverture locale, puis le lien « Télécharger LibreGED Companion ». Décompressez l'archive sur votre ordinateur. Les scripts fournis et les instructions de leur fichier `LISEZMOI.md` enregistrent le protocole `libreged://`. Sous LMDE : ouvrir un terminal dans le dossier décompressé, exécuter `chmod +x install-linux.sh` puis `./install-linux.sh`. Python 3 et Tkinter sont nécessaires. Windows et macOS disposent de scripts non signés, à valider sur ces systèmes.

Revenez à LibreGED et demandez l'ouverture. Cliquez « Ouvrir le document maintenant » puis autorisez le navigateur à lancer le Companion. Le lien expire après 90 secondes et n'est valable qu'une fois ; le bouton « Nouveau lien » permet de recommencer. Un navigateur ne permet pas de confirmer de façon fiable qu'un gestionnaire de protocole est installé ; l'absence de fenêtre peut signaler une association manquante ou un refus du navigateur. Les appareils mobiles ne disposent pas de Companion natif dans cette version.

Le certificat HTTPS du serveur doit être reconnu par le Companion. Une exception ajoutée au navigateur ne suffit pas. Avec un certificat public reconnu, aucune manipulation supplémentaire du certificat n’est nécessaire. À la première ouverture d’une bibliothèque inconnue, choisissez « Cette fois » ou « Mémoriser » après avoir vérifié son adresse. En mode autonome intégré HTTP, cette étape disparaît. Ne désactivez pas la vérification TLS.

### Bibliothèque équipée d’un certificat privé ou autosigné

Si le Companion signale que le certificat n’est pas reconnu, cliquez sur « Configurer… ». Demandez à l’administrateur le fichier **public** `cert.pem` (un seul certificat PEM, pas de clé privée) ainsi que son empreinte SHA-256, par un canal distinct et fiable. Sur le serveur, l’administrateur obtient l’empreinte par :

```bash
openssl x509 -in /chemin/vers/cert.pem -noout -fingerprint -sha256
```

1. Vérifiez que l’adresse proposée est bien celle de votre bibliothèque.
2. Sélectionnez le certificat public, puis saisissez l’empreinte communiquée (la valeur hexadécimale après `=` ; les deux-points et espaces sont acceptés).
3. Cliquez « Vérifier et enregistrer ». Le Companion vérifie l’empreinte, la chaîne TLS, le nom réseau et la disponibilité du protocole LibreGED avant de conserver le certificat.
4. Revenez dans LibreGED et demandez un **nouveau lien** : le ticket précédent est temporaire.

Ce certificat reste propre au Companion, pour l’origine exacte (schéma, nom et port). Il n’est ni installé dans le système ni partagé avec le navigateur. Le navigateur doit lui aussi avoir une connexion de confiance ; un certificat public reconnu reste la solution la plus simple pour l’ensemble des clients. En cas de renouvellement d’un certificat privé, reconfigurez-le après avoir vérifié sa nouvelle empreinte auprès de l’administrateur.

Le bouton « Paramètres » de la fenêtre Companion permet de configurer un certificat avant une erreur, retirer une bibliothèque mémorisée et son certificat, ou choisir la langue et le thème clair/sombre (appliqués à la prochaine ouverture). Le retrait ne supprime pas les documents et ne révoque pas les sessions/tickets déjà émis par le serveur. On peut aussi ouvrir les paramètres avec `python3 companion/companion.py --settings` (depuis les sources), ou `~/.local/bin/libreged-companion --settings` si le module Linux a été installé. Ne copiez jamais la clé privée vers les clients.

## Enregistrer ses modifications

1. Choisissez « Modifier le document dans la GED ».
2. Travaillez dans LibreOffice (ou votre logiciel habituel), puis enregistrez normalement.
3. Revenez dans la fenêtre LibreGED et cliquez « Enregistrer les modifications dans la GED ».
4. Attendez la confirmation. Consultez l'historique des versions dans LibreGED pour vérifier que l'ancienne version a été conservée.
5. Fermez le fichier dans votre application avant de terminer le Companion. Si la copie de travail diffère de la dernière version confirmée, le Companion la conserve au lieu de la supprimer. Vous pouvez l'enregistrer ailleurs depuis sa fenêtre.

L’interface du Companion est disponible en français et anglais. En mode autonome intégré, elle reprend la langue de LibreGED ; en réseau, choisissez la langue dans les paramètres (appliquée à la prochaine ouverture) ou laissez le choix système. Les détails techniques du serveur et les dialogues de sélection de fichiers du système peuvent conserver leur langue d’origine. Une modification non enregistrée dans le logiciel habituel ne peut pas être détectée par le Companion. Les fichiers de travail sont conservés dans le cache privé de votre compte. Seules les copies de lecture temporaires sont nettoyées automatiquement après sept jours ; les copies de modification restent disponibles jusqu'à suppression explicite. Sous Linux, le répertoire est `~/.cache/libreged-companion/work` (ou sous `$XDG_CACHE_HOME` si défini). Une suppression classique n'est pas un effacement cryptographique.

## Recette isolée sous LMDE

Arrêter les autres instances, extraire l'archive, puis :

```bash
./DEMARRAGE_LOCAL.sh --data "$HOME/.local/share/LibreGED-NG-test-v050" --port 8767
```

Créer une bibliothèque distincte, par exemple `~/LibreGED-Test-v050`. Importer un petit fichier ODT ou XLSX sans macros et sans données privées. Tester la copie, la modification avec retour, l'historique puis la restauration. Ouvrir le même fichier deux fois en modification, réintégrer la première copie, puis tenter la réintégration de la seconde : LibreGED doit refuser le conflit et conserver la copie locale. Fermer le logiciel avant de supprimer une copie temporaire.

Tests développeur : `python3 -m unittest discover -s tests -p test_native_companion.py` ; `node --test tests/test_native_companion_ui.cjs`. La recette graphique automatisée Linux peut être exécutée avec `xvfb-run -a python3 tests/smoke_companion_gui_linux.py` (Tkinter et Xvfb requis). Elle utilise les vrais widgets Tk et une bibliothèque temporaire ; elle simule l'application bureautique, pas les clics d'un navigateur réel.

Tests supplémentaires : `python3 -m unittest discover -s tests -p test_companion_trust.py` (OpenSSL requis) et `xvfb-run -a python3 tests/smoke_companion_dialogs_linux.py` (Tkinter et Xvfb). Ils testent le refus de certificats et d’empreintes invalides, une réintégration réelle en HTTPS, et les nouveaux dialogues FR/EN.

Les installateurs autonomes, la génération et le renouvellement automatiques des certificats côté serveur, leur reconnaissance par les navigateurs, les validations natives Windows et macOS et la sauvegarde des versions natives restent à finaliser.
