# LibreGED NG 1.0.1 — Guide utilisateur

[English](USER_GUIDE.md) · [Accueil](README.md) · [Installation](INSTALLATION.md) · [Administration](ADMINISTRATION.md)

## 1. Découvrir l'interface

LibreGED NG organise les documents réels d'une bibliothèque. En mode autonome, vous choisissez le dossier ; en réseau, l'administrateur vous donne une adresse HTTPS et un compte.

| Zone | Utilité |
|---|---|
| Bibliothèque | Parcourir les dossiers et choisir un document |
| Recherche et tags | Retrouver les fichiers selon plusieurs termes ou étiquettes |
| Aperçu | Consulter le document sans l'ouvrir dans une application externe |
| Fiche document et métadonnées | Consulter et compléter les informations selon vos droits |
| Menu général et avatar | Accéder aux fonctions générales, préférences et profil |

Les actions disponibles dépendent des droits et du document sélectionné. Les menus contextuels regroupent les commandes de bibliothèque et de document.

## 2. Ranger et importer

Sélectionnez le dossier de destination. Dans le menu Bibliothèque, choisissez l'importation de fichiers ou de dossier ; vous pouvez également glisser-déposer vos fichiers dans l'interface. Vérifiez leur apparition et l'aperçu. Pour créer un classement, utilisez Nouveau dossier, puis les actions de renommage, déplacement et couleur selon vos droits. Commencez par une petite bibliothèque de test avant d'importer de nombreux documents.

Les documents et la base de métadonnées sont distincts. Ne modifiez pas directement la base SQLite. Évitez les écritures concurrentes hors LibreGED sur le NAS.

## 3. Retrouver et consulter

Saisissez quelques mots dans la recherche, ou sélectionnez un tag pour filtrer les résultats. Les tags sont des étiquettes : par exemple Facture, Maison ou 2026. Un fichier peut avoir plusieurs étiquettes. Sélectionnez un document pour consulter l'aperçu puis sa fiche. Les formats pris en charge dépendent de la prévisualisation disponible ; LibreOffice est facultatif pour les formats Office. Si un aperçu manque, utilisez le téléchargement ou l'ouverture native.

**Rafraîchir** remet la vue à son état initial (recherche, filtres, sélection). **Réindexer**, réservé à l'administration, met à jour l'inventaire sans remettre volontairement la vue à zéro. Ne réindexez jamais lorsque le stockage documentaire est absent.

## 4. Ouvrir ou modifier un document avec Companion

Companion est facultatif. Il ouvre un document dans un logiciel installé sur votre ordinateur, sans donner au navigateur un accès direct au stockage du serveur.

| Action | Effet |
|---|---|
| Ouvrir une copie locale | La modification éventuelle de la copie ne change pas l'original |
| Modifier le document dans la GED | Une copie de travail peut être réintégrée avec votre confirmation ; la version précédente est conservée |

Pour modifier, sélectionnez le document, ouvrez le menu d'actions et choisissez l'ouverture dans une application locale puis la modification dans la GED. Enregistrez d'abord dans votre logiciel habituel, revenez à Companion et cliquez sur Enregistrer les modifications dans la GED. Vérifiez la confirmation et l'historique des versions. Si une autre personne a déjà modifié le fichier, le remplacement concurrent est refusé. Ne fermez pas Companion avant d'avoir enregistré ou conservé votre copie de travail. Le remplacement et la restauration des versions sont réservés à l'administrateur dans le guide de référence.

En mode autonome, le Companion intégré évite une installation séparée. En réseau, téléchargez-le depuis l'action d'ouverture native sur **le poste client**. Extrayez son archive et suivez son LISEZMOI (Python 3 et Tkinter requis pour les scripts). Sous Linux, dans le dossier extrait : `chmod +x install-linux.sh` puis `./install-linux.sh`. Les scripts Windows/macOS ne disposent pas d'une recette complète. Aucun Companion natif mobile n'est proposé.

Autorisez l'ouverture du protocole `libreged://` seulement pour votre bibliothèque connue. Le lien est temporaire (90 secondes, usage unique) ; demandez un nouveau lien si nécessaire. Pour un certificat privé, demandez à l'administrateur le certificat public et son empreinte via un canal fiable ; ne désactivez jamais TLS. Voir [guide Companion détaillé](GUIDE_COMPANION.md).

## 5. Supprimer et restaurer

Utilisez le menu d'actions pour déplacer les éléments vers la corbeille selon vos droits. Consultez la corbeille pour récupérer un élément encore conservé. Ne comptez pas sur la corbeille ni l'historique des versions comme unique sauvegarde.

## 6. Profil et préférences

Cliquez sur votre avatar pour accéder à Mon profil, modifier votre présentation et, pour les comptes concernés, changer votre mot de passe. Une reconnexion peut être nécessaire. Les préférences permettent d'adapter la présentation ; les options disponibles dépendent du mode et du compte. En réseau, contactez l'administrateur si un dossier n'est pas accessible.

## 7. Sauvegarder et quitter

L'administrateur ouvre Sauvegarde et restauration depuis le menu général. Choisissez un emplacement distinct des documents, une protection adaptée et vérifiez régulièrement la restauration sur une copie indépendante. Voir [Administration](ADMINISTRATION.md). Fermez les documents ouverts, terminez les réintégrations Companion et utilisez Quitter dans le contrôleur Desktop : fermer l'onglet ne suffit pas toujours à arrêter le moteur.

## 8. En cas de problème

| Symptôme | Action |
|---|---|
| Bibliothèque indisponible | Arrêter, vérifier le disque ou le montage ; ne pas créer un dossier vide de substitution |
| Document inaccessible | Vérifier le dossier et les droits avec l'administrateur |
| Companion ne démarre pas | Vérifier son installation sur le client, le protocole et demander un nouveau lien |
| Certificat non reconnu | Contacter l'administrateur, ne pas contourner l'alerte |
| Aperçu absent | Essayer le téléchargement ou l'ouverture native |

Pour signaler un problème : [GitHub Issues](https://github.com/technifree/LibreGED-NG/issues). Indiquez la version, le système, l'édition et les étapes de reproduction. Ne transmettez jamais de documents privés, de clés ni de mots de passe.
