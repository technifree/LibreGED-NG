# Guide utilisateur : LibreGED NG 1.0.0-rc1

## Installer et démarrer

Linux : installer le DEB avec le gestionnaire de paquets ou rendre l'AppImage exécutable et l'ouvrir. Windows : lancer l'EXE d'installation Desktop. macOS : ouvrir le DMG et copier l'application dans Applications ; la RC n'est pas notarisée, ne pas désactiver les protections système. Portable : extraire l'archive entière dans un dossier accessible en écriture ; conserver le marqueur et les données avec le programme. Voir [Portable](PORTABLE.md).

Au premier lancement, choisir le mode autonome et un dossier documentaire de test. L'interface s'ouvre dans un navigateur ou une fenêtre applicative selon le système. En réseau, ouvrir l'URL HTTPS fournie par l'administrateur et saisir ses identifiants. Ne pas ignorer une alerte de certificat.

## Utiliser la bibliothèque

Importer les fichiers depuis le menu de la bibliothèque ou par glisser-déposer. Sélectionner un dossier ou un document pour consulter l'aperçu, la fiche et les métadonnées. Les tags permettent de filtrer la bibliothèque ; la recherche accepte plusieurs termes. Les actions de renommage, déplacement et suppression dépendent des droits accordés. La corbeille permet de récupérer les éléments encore conservés. Le bouton Rafraîchir réinitialise la vue ; la réindexation actualise l'inventaire.

## Modifier un document

Le Companion facultatif ouvre une copie temporaire ou permet, si autorisé, de modifier puis réintégrer un document. Enregistrer dans l'application externe, puis confirmer la réintégration dans Companion. Vérifier la nouvelle version. Voir [Companion](GUIDE_COMPANION.md). Ne pas confondre l'ouverture d'une copie et la modification de l'original.

## Sauvegarder et récupérer

Dans le menu général, ouvrir Sauvegardes (administrateur). Choisir un emplacement distinct des documents, activer le chiffrement si nécessaire et conserver le mot de passe séparément. Après redémarrage, déverrouiller la planification chiffrée manuellement. Tester une restauration dans un nouveau dossier avant toute migration. Voir [guide de sauvegarde](GUIDE_SAUVEGARDE.md). Ne jamais supprimer l'ancienne bibliothèque avant vérification de la nouvelle.

## Arrêter et dépanner

Fermer la fenêtre ne signifie pas toujours arrêter le moteur. Utiliser Quitter dans le contrôleur Desktop. En serveur, l'administrateur utilise les commandes du [guide Server](SERVER.md). Si le NAS devient indisponible, interrompre les opérations, vérifier le montage et redémarrer le service ; ne pas réindexer un dossier vide de substitution. Pour signaler une anomalie, indiquer version, OS, édition et étapes de reproduction, sans documents ni secrets.
