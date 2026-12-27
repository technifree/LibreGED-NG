# LibreGED NG — Préférences v0.1.37 (spécification fonctionnelle)

## Objectif graphique

Une fenêtre de préférences crédible pour une application de gestion documentaire : navigation par rubriques, liste de réglages alignés, typographie sobre, séparateurs fins, pas d'icône décorative dans chaque ligne, pas de grands pavés encadrés. Navigation en colonne à partir d'une largeur confortable et sous forme d'onglets horizontaux sur écran étroit.

## Rubriques et comportements

| Rubrique | Champ / action | Visibilité | Stockage / effet |
| --- | --- | --- | --- |
| Général | Thème prédéfini | Tous | `libreged-theme` local, appliqué immédiatement |
| Général | Thèmes personnels (nom, clair/sombre, fond, panneaux, texte, accentuation) | Tous | `libreged-personal-themes` local ; max 32 à la relecture |
| Général | Langue Français / English | Tous | `libreged-lang` local |
| Général | Affichage des métadonnées | Tous | Les métadonnées constituent désormais le troisième onglet du panneau principal ; l’ancien réglage de repli a été supprimé en v0.1.40 |
| Général | Affichage des tags sphère / liste | Tous | Préférence locale ; change l'affichage immédiatement |
| Général | Animation de la sphère | Tous | Préférence locale ; `prefers-reduced-motion` prioritaire |
| Général | Défilement des noms longs | Tous | Préférence locale ; `prefers-reduced-motion` prioritaire |
| Bibliothèque | Chemin documentaire et copie | Tous | Lecture seule ; défini par les arguments du processus |
| Bibliothèque | État LibreOffice / pdftotext | Tous | Affiché selon `api/bootstrap.features` |
| Bibliothèque | Relancer index | Admin | Action HTTP `reindex` avec session et CSRF |
| Comptes et accès | Identité / rôle | Tous | Session authentifiée côté serveur |
| Comptes et accès | Déconnexion | Mode réseau | API de déconnexion existante |
| Comptes et accès | Gestion des comptes | Admin | Ouvre l'outil existant ; vérifications serveur intactes |
| Numérisation | Scanner préféré | Déposants | Identifiant SANE enregistré localement, validé lors du scan |
| Numérisation | Source, résolution, couleur, format, pages | Tous | Valeurs locales par défaut, vérifiées par l'API au dépôt |
| Maintenance | Export/import métadonnées | Admin | Fonctions existantes sécurisées par session/CSRF |
| Maintenance | Journal et index | Admin | API existantes ; aucune action destructive implicite |
| À propos | Version, mode, moteur et dossier | Tous | Données serveur de `bootstrap` |

## Principes de sécurité

- Une préférence dans `localStorage` **ne peut pas** conférer de permission, désactiver l'authentification serveur, autoriser une suppression ou modifier les ACL de dossiers.
- Les comptes Lecteur et Contributeur conservent leurs rôles existants. Un compte Lecteur n'a ni la gestion des comptes ni les commandes de maintenance.
- Les données des réglages ne contiennent ni mot de passe, ni clé HTTPS, ni identifiants NAS.
- Le chemin racine et les options réseau restent administrés par la commande de démarrage et le service systemd.
- Les fonctionnalités annoncées mais non livrées (OCR, politique de sessions, changements d'emplacement depuis le navigateur, permissions configurables depuis des cases locales) ne sont pas proposées comme des contrôles actifs.

## Validation

- Les réglages de langue, thème, affichage et scan persistent dans le navigateur.
- Les six rubriques restent accessibles au clavier, avec un état d'onglet sélectionné et des contrôles étiquetés.
- Le mode autonome est fonctionnel et ne demande pas les comptes réseau.
- En mode serveur, les comptes non administrateurs ne peuvent pas accéder aux opérations administratives.
- Aucune mise à jour de la base SQLite, des fichiers GED ou des certificats n'est effectuée par cette évolution.
