# Sauvegarde et restauration — LibreGED NG 0.6.0

Version de recette : utilisez uniquement une bibliothèque de test. L'interface est disponible en français et anglais. Une sauvegarde n'est réellement utile que si sa restauration a été essayée.

## 1. Choisir la protection

- **ZIP classique (.zip)** : documents et données non chiffrés. L'intégrité est vérifiée avec SHA-256 et SQLite, mais ce format ne protège pas contre un auteur malveillant capable de réécrire le manifeste. Conservez l'archive dans un emplacement protégé.
- **Archive chiffrée (.lgbak)** : l'ensemble du ZIP, noms et manifeste compris, est chiffré par AES-256-GCM. Un mot de passe distinct du compte administrateur est requis. Utilisez de préférence une phrase de passe longue et unique (12 caractères au minimum pour une nouvelle protection). Sans ce mot de passe, il n'existe pas de procédure de récupération. Notez-le dans votre gestionnaire de mots de passe ou conservez-le dans un endroit sûr distinct des archives.

Le chiffrement nécessite le paquet Python `cryptography`. Sous Debian, Ubuntu ou LMDE :

```sh
python3 -c "from cryptography.hazmat.primitives.ciphers.aead import AESGCM; print('OK')"
# Uniquement si la commande précédente échoue :
sudo apt install python3-cryptography
```

Sur Windows/macOS avec un environnement Python approprié : `python -m pip install -r requirements-crypto.txt` (ou `python3` selon l'installation, dans un environnement virtuel si le système l'exige). L'installation automatique dans les futurs paquets reste à faire. Le ZIP classique reste utilisable sans cette dépendance. Aucune connexion Internet n'est nécessaire pour sauvegarder ou restaurer une fois le paquet installé.

## 2. Sauvegarder depuis LibreGED

1. Ouvrez le menu général **Sauvegarde et restauration** avec le compte administrateur.
2. Si vous souhaitez modifier la destination par défaut, ouvrez **Paramètres de sauvegarde** et choisissez un dossier de destination absolu, distinct des documents et des données internes. En réseau, il s'agit d'un chemin du serveur, pas du poste client. Il peut être sur un NAS ou un disque externe accessible par le serveur. Ne partagez pas ce dossier avec les utilisateurs.
3. Dans **Paramètres de sauvegarde → Protection des sauvegardes**, si vous souhaitez chiffrer les archives, cochez **Chiffrer toutes les nouvelles sauvegardes (AES-256)**, saisissez et confirmez une phrase de passe. Cliquez sur **Enregistrer les paramètres**. Le serveur doit utiliser HTTPS en mode réseau pour recevoir ce mot de passe ; le mode autonome utilise la boucle locale.
4. De retour à l’accueil, cliquez sur **Sauvegarder maintenant**. Si la protection est verrouillée, le bouton ambre **Déverrouiller et sauvegarder** ouvre la saisie du mot de passe dans la même fenêtre. Après validation, la sauvegarde chiffrée démarre automatiquement. Cette action utilise les réglages enregistrés et ne les modifie pas. Le résultat apparaît dans l'historique avec son format. Ne confondez pas la réussite de la création avec une vérification d'intégrité effectuée ultérieurement : l'historique n'est pas un inventaire du disque en temps réel.

Le chiffrement s'applique aux nouvelles archives uniquement. Les ZIP précédents restent non chiffrés. Pour changer le mot de passe des prochaines sauvegardes, cochez l'option correspondante, saisissez et confirmez le nouveau mot de passe puis enregistrez. Les anciennes archives gardent leur mot de passe. Désactiver le chiffrement nécessite une confirmation dans l'interface et ne déchiffre pas les anciennes archives.

## 3. Sauvegardes automatiques

Depuis l’accueil, ouvrez **Sauvegarde automatique**. Activez la planification et choisissez la fréquence (quotidienne, chaque lundi ou premier du mois), l'heure locale du serveur et le nombre d'archives automatiques à conserver (0 = toutes). Enregistrez les paramètres. LibreGED doit fonctionner à l'heure prévue.

- Le mot de passe de sauvegarde n'est conservé qu'en mémoire du moteur en cours d'exécution. Le fichier `backup-settings.json` contient un vérificateur de mot de passe salé, non le mot de passe ni une clé de déchiffrement récupérable. Protégez tout de même les données du serveur et utilisez une phrase de passe robuste.
- Après chaque redémarrage, les sauvegardes chiffrées sont **verrouillées** jusqu'à ce qu'un administrateur saisisse de nouveau la phrase de passe avec le bouton ambre **Déverrouiller la protection** de l’accueil (sans déclencher de sauvegarde manuelle), ou **Déverrouiller et sauvegarder** pour lancer aussi une sauvegarde manuelle. La dernière échéance manquée est alors rattrapée. Un mot de passe incorrect est refusé. Il n'y a **aucun retour silencieux** à un ZIP non chiffré. Le stockage sécurisé d'un secret permettant de redémarrer sans intervention reste à étudier avant la publication définitive.
- La rotation ne concerne que les sauvegardes automatiques du profil dans le dossier actuel et du même type (ZIP ou chiffré). Elle intervient après création et vérification d'une nouvelle archive. Les archives manuelles, inconnues, altérées, importées d'un autre profil ou devenues invérifiables avec le nouveau mot de passe ne sont pas supprimées automatiquement. Le nombre retenu peut donc être supérieur à la valeur de rotation.
- Une tentative échouée n'est pas répétée en boucle ; relancez manuellement après correction. La progression indique les entrées copiées puis les phases de chiffrement et de vérification.

## 4. Assistant indépendant : sauvegarder, vérifier, restaurer

Arrêtez toutes les instances LibreGED utilisant la bibliothèque et fermez les documents ouverts dans le Companion et les logiciels bureautiques. Cessez également les modifications directes sur le NAS. Dans le dossier des sources, lancez par exemple :

```sh
python3 sauvegarde.py --gui --data "$HOME/.local/share/LibreGED-NG-test-v050"
```

L'assistant retrouve le dossier documentaire du profil. Pour une sauvegarde hors ligne, choisissez le format (le chiffrement est présélectionné si le profil l'utilise) et un fichier neuf hors de la bibliothèque et des données. Si vous créez une archive chiffrée, saisissez et confirmez sa phrase de passe.

Pour **vérifier**, sélectionnez une archive `.zip` ou `.lgbak` puis cliquez sur Vérifier. L'assistant demande le mot de passe uniquement pour une archive chiffrée. Il authentifie tous les blocs chiffrés avant de contrôler le ZIP interne, les empreintes des fichiers et l'intégrité de SQLite. Une archive chiffrée altérée ou un mauvais mot de passe sont refusés.

Pour **restaurer**, sélectionnez une archive, choisissez un dossier de récupération neuf, puis cliquez sur Restaurer. Aucun dossier existant n'est écrasé. Deux dossiers `Documents` et `data` sont créés. Une erreur de validation ou de mot de passe empêche la restauration. Pour ouvrir une restauration autonome :

```sh
./DEMARRAGE_LOCAL.sh --data "/chemin/recuperation/data" --port 8768
```

Vérifiez les documents, tags, corbeille et versions. Pour un profil réseau, vérifiez les chemins des certificats et des clés avant de démarrer. Ne lancez pas deux moteurs sur le même port.

## 5. Contenu et migration

L'archive contient les documents et dossiers vides, la base SQLite (métadonnées, couleurs, comptes, permissions et avatars), la corbeille, les anciennes versions et le profil si présent. Le fichier de planification et l'historique existant au moment de la sauvegarde sont désormais inclus. L'historique est une liste d'opérations, pas une copie de toutes les archives antérieures.

À la restauration, LibreGED adapte le chemin documentaire. Par sécurité, les tâches automatiques restent désactivées ; fréquence, heure, rétention et préférence de chiffrement sont conservées. Le dossier de sauvegarde est réinitialisé à un emplacement adapté au nouveau profil. L'historique d'origine est affiché comme historique importé et exclu de toute rotation. Vérifiez le nouveau dossier de destination avant de réactiver la planification. Si la préférence de chiffrement était active, saisissez le mot de passe de planification ou choisissez un nouveau mot de passe pour les futures archives.

Les clés et certificats TLS, journaux, caches, préférences du navigateur et réglages du Companion sont exclus. Sauvegardez séparément les clés TLS avec des droits restreints. Les mots de passe historiques fournis par environnement ne sont pas inclus. Les ZIP vérifiables des alpha1/alpha2 sont lisibles ; les archives plus anciennes sans manifeste ne sont pas prises en charge.

## 6. Ligne de commande (administrateurs)

```sh
python3 sauvegarde.py --root /chemin/documents --data /chemin/data --out /chemin/backup.zip
python3 sauvegarde.py --encrypt --root /chemin/documents --data /chemin/data --out /chemin/backup.lgbak
python3 sauvegarde.py --verify /chemin/backup.lgbak
python3 sauvegarde.py --restore /chemin/backup.lgbak --root /nouveau/Documents --data /nouveau/data
```

Les commandes chiffrées demandent le mot de passe sans l'afficher ; aucun argument de mot de passe n'est accepté. Utilisez `--encrypt` explicitement pour une nouvelle archive chiffrée. La restauration peut également reconfigurer le réseau en fournissant ensemble `--hostname`, `--https-cert`, `--https-key`, `--port`.

## 7. Limites et précautions

- Pendant une sauvegarde intégrée, les écritures LibreGED sont suspendues. Les consultations restent possibles, mais certaines opérations peuvent attendre la fin d'un verrou. Les écritures externes (accès direct au NAS, synchronisation, autre logiciel) doivent être arrêtées ; la détection des changements externes n'est pas une garantie de snapshot de stockage.
- Les opérations de chiffrement, de déchiffrement et de contrôle SQLite utilisent des fichiers temporaires **en clair** dans des répertoires privés du volume temporaire du système. Ils sont supprimés à la fin normale ou sur erreur gérée, mais un arrêt brutal peut laisser des traces et la suppression n'est pas un effacement sécurisé. Utilisez un volume temporaire local chiffré et protégé ; assurez-vous qu'il dispose de la place nécessaire pour au moins une archive ZIP complète et la copie SQLite. Seuls les octets chiffrés sont écrits dans le répertoire de destination d'une nouvelle sauvegarde `.lgbak`.
- Les liens symboliques, fichiers spéciaux, noms non portables et collisions de casse sont refusés. Le verrou ne protège pas contre d'anciennes versions ni contre un autre profil utilisant la même bibliothèque.
- L'enveloppe chiffrée est spécifique à LibreGED ; conservez cet outil et la documentation du format avec vos sauvegardes. Voir `FORMAT_SAUVEGARDE.md`. La cryptographie repose sur une bibliothèque éprouvée, mais ce format applicatif n'a pas encore fait l'objet d'un audit indépendant.
- Windows/macOS et les bibliothèques NAS importantes restent à valider. Conservez plusieurs copies sur des supports distincts, et testez périodiquement leur restauration.

## Restauration guidée et basculement réversible (alpha6)

Dans **Sauvegarde et restauration → Restaurer mes documents** :

1. Choisissez une sauvegarde par date, ou **Autre fichier…** pour importer une archive ZIP/LGBAK (4 Gio maximum). Les archives LGBAK demandent leur mot de passe. Les **Options avancées** permettent de choisir un chemin sur le serveur et de vérifier une archive sans restaurer.
2. Choisissez **Retrouver ma bibliothèque** pour activer la copie restaurée ou **Créer une copie indépendante** pour ne pas modifier la bibliothèque active. L’activation est réservée au profil installé sans `--root` imposé ; le mode réseau doit avoir été configuré par l’assistant. En mode historique, seule la copie indépendante est proposée.
3. Vérifiez le récapitulatif et confirmez. L’intégrité est contrôlée pendant la restauration. Le moteur crée par défaut un dossier unique à côté du profil de lancement (ou des données du serveur en mode historique). L’option **Choisir un emplacement différent** permet de saisir un autre chemin absolu inexistant dont le parent existe. Aucun dossier existant n’est écrasé.

Prévoyez un disque local suffisamment spacieux : le nouveau dossier contient à la fois `Documents` et `data` (SQLite ne doit pas être placé sur un partage SMB/NFS). Pour une bibliothèque volumineuse sur NAS, choisissez un emplacement adapté ; ne lancez pas cette alpha sur la production. Une restauration activée est un remplacement logique, pas un écrasement des anciens dossiers.

Fermez les documents ouverts dans le Companion et stoppez toute écriture externe sur le NAS avant de confirmer le remplacement. Une fois la copie préparée, le moteur suspend les nouveaux accès, attend les requêtes en cours et crée puis vérifie une archive de sécurité dans le dossier de sauvegarde actuel. Elle respecte la protection actuelle : si le chiffrement est actif et verrouillé, saisissez le mot de passe de la protection actuelle directement à l’étape 2. Il peut être différent du mot de passe de l’archive à restaurer. Aucun retour silencieux au ZIP clair. La sauvegarde de sécurité est exclue de la rotation automatique. Prévoyez l’espace pour la copie restaurée, la sauvegarde de sécurité et les fichiers temporaires.

Le moteur initialise le profil candidat avant de publier atomiquement le fichier `active-library.json` dans le **profil de lancement initial**. Le serveur HTTP(S) conserve son adresse et son port ; les sessions, jetons CSRF et tickets Companion ne sont pas réutilisés. Les comptes secondaires et les droits sont ceux de la sauvegarde, mais le mot de passe admin et la configuration réseau/HTTPS actuels sont conservés. Le navigateur qui a demandé le basculement se recharge ; en réseau, reconnectez-vous. Les réglages de sauvegarde récupérés sont conservés avec planification désactivée. Vérifiez le chiffrement et la destination avant de la réactiver.

Au prochain démarrage, utilisez exactement le même lanceur et le même `--data` initial, sans `--root`. Ne déplacez pas le profil initial ni le dossier restauré. Les versions antérieures à l’alpha5 ignorent le sélecteur : ne rétrogradez pas sans vérifier quelle bibliothèque vous ouvrez. Le fichier de sélection n’est pas inclus dans les archives documentaires. Une erreur de sauvegarde, d’initialisation ou de publication du sélecteur avant validation laisse la bibliothèque précédente active. La copie restaurée peut rester sur disque ; choisissez un nouveau dossier pour réessayer.

La première étape de restauration donne accès à la dernière archive de sécurité, si elle existe. Vous pouvez sélectionner cette archive pour restaurer à nouveau. Si le moteur ne démarre plus après un basculement, arrêtez-le, ouvrez `RECUPERATION.sh` (Linux), `RECUPERATION.command` (macOS) ou `RECUPERATION.bat` (Windows), sélectionnez le profil de lancement initial et choisissez **Réactiver le profil précédent**. Le moteur doit être arrêté ; la base précédente est vérifiée et le sélecteur est modifié sans supprimer de documents. Au prochain démarrage, les anciens comptes, mots de passe et réglages seront réactivés. Cette opération requiert un sélecteur lisible et un profil précédent disponible. Le raccourci système définitif reste à intégrer aux installateurs.

Les tests natifs Windows/macOS, le remplacement physique en conservant exactement le chemin NAS et l’intégration d’un mécanisme de sélection de dossiers séparés pour documents et données restent ouverts. N’utilisez pas cette alpha sur votre bibliothèque de production.
