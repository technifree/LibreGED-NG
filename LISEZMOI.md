# LibreGED NG v1.0.0-rc1 — Préparation de la distribution autonome

> RC1 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

Candidat macOS Intel/ARM64 et Portable : lire `MACOS.md`, `PORTABLE.md` et `RELEASE_CHECKLIST.md` ; pour Windows, voir `WINDOWS.md`. La version Linux alpha2.5 a été validée sous LMDE/Cinnamon/X11. Version consolidée sur la base de l’alpha6.3 validée sous LMDE. Les sections historiques suivantes ne sont pas des instructions de mise à jour de cette archive complète. Accueil à deux actions, réglages séparés, restauration guidée et destination automatique. La restauration conserve les originaux. Import Web limité à 4 Gio ; chemins serveur et historique également disponibles. Les lanceurs de récupération hors ligne restent disponibles. Voir `GUIDE_SAUVEGARDE.md` pour l’installation de la dépendance facultative, la sauvegarde, le déverrouillage après redémarrage et la restauration. Le mot de passe de sauvegarde est indépendant de celui du compte administrateur. Les archives ZIP des alpha1/alpha2 restent prises en charge.

---

# LibreGED NG v0.1.54 — Panneaux arrondis et disposition responsive

Correctif destiné **uniquement à LibreGED NG v0.1.53**.

## Évolutions

- Bibliothèque : panneau autonome à **quatre coins arrondis** (en-tête, tags animés, arborescence et bas de panneau inchangés).
- Document : deux pavés distincts à droite, avec **en-tête autonome** et **zone onglets + aperçu/fiche/métadonnées** reliées dans un seul conteneur visuel arrondi.
- Espacement léger entre les panneaux, séparation redimensionnable conservée sur ordinateur.
- Sur écran étroit (720 px ou moins), panneaux empilés verticalement et défilement accessible sans débordement horizontal.
- Aucun changement des API, de l'indexation, de SQLite, des documents, des droits ou des préférences.

## Contrôles

Tester les vues Aperçu, Fiche document et Métadonnées, l'arborescence, les tags animés et le redimensionnement de la séparation. Sur tablette/téléphone, vérifier que les deux pavés restent accessibles par défilement vertical.

---

# LibreGED NG v0.1.53 — Palette compacte et couleurs personnalisées

Correctif destiné exclusivement à **LibreGED NG v0.1.52**.

- **Couleur du dossier** : la modale affiche un seul aperçu du dossier sélectionné, une rangée de sept petites icônes colorées (Standard, Bleu, Vert, Orange, Violet, Rose, Gris), et un sélecteur pour choisir une **couleur personnalisée**. Aucun bouton massif par couleur.
- **Utilisation** : choisir une couleur, visualiser l'aperçu, cliquer sur **Enregistrer**. **Réinitialiser** sélectionne Standard ; enregistrer pour confirmer. Fermer la fenêtre annule les choix non enregistrés.
- **Application** : les couleurs personnalisées sont appliquées aux icônes de l'arborescence et à la vue par icônes. Les teintes déjà enregistrées sont retrouvées à la réouverture.
- **Compatibilité** : les couleurs existantes restent inchangées. Les teintes personnalisées sont enregistrées au format hexadécimal `#rrggbb` dans le champ SQLite existant ; aucune migration du schéma ni modification des documents. Déplacement, renommage, corbeille, restauration et indexation conservent les couleurs.
- **Sécurité** : l'API valide strictement les couleurs parmi les codes connus ou les chaînes hexadécimales `#RRGGBB`. Le frontend n'insère jamais une valeur non validée en tant que CSS ou classe arbitraire.
- **Périmètre** : aucun changement de permissions, de tags, de recherche, de menus, de comptes, de PWA ou du compagnon natif.

**Validation** : 115 tests Python et 78 tests JavaScript réussis. Le navigateur de test ne peut pas ouvrir l'application locale dans cet environnement ; vérifier le rendu final sur le serveur NAS.

---

# LibreGED NG v0.1.52 — Sphère de tags et finitions globales

Correctif destiné exclusivement à **LibreGED NG v0.1.51**.

- **Tags :** le panneau est de nouveau ouvert en mode **sphère 3D** lors de la première visite après mise à jour. La correction neutralise une seule fois l'ancien état replié mémorisé par le navigateur. Les tags enregistrés et les filtres ne sont pas modifiés.
- **Choix utilisateur :** après cette remise en état, replier le panneau ou passer en mode liste reste possible et mémorisé. L'animation s'arrête lorsque le panneau est replié ou que la réduction des mouvements est demandée.
- **Finitions :** boutons ronds, états de survol/focus, menus contextuels, interlignes et fenêtres modales harmonisés avec les couleurs du thème actif, y compris en vue étroite.
- **Périmètre :** aucune modification des API, de la base SQLite, des comptes, des documents, ni du compagnon natif.

**Validation :** 113 tests Python et 75 tests JavaScript réussis. Vérification navigateur de bout en bout non disponible dans cet environnement ; à confirmer sur le serveur NAS.

---

# LibreGED NG v0.1.51 — Boutons ronds et interface allégée

Mise à jour destinée exclusivement à **LibreGED NG v0.1.50**.

## Nouveautés de la v0.1.51

- **Trois boutons ronds en haut** : rafraîchir, menu général, avatar du profil.
- **Avatar seul** pour l’accès au profil, sans capsule ni entourage visible.
- **Menus Bibliothèque et Actions** désormais accessibles par des boutons ronds compacts.
- **Comportements inchangés** : mêmes menus, mêmes droits, mêmes commandes derrière ces boutons.

---

# LibreGED NG v0.1.50 — Mot de passe discret, fond d’avatar et rafraîchissement direct

Correctif destiné à **LibreGED NG v0.1.49 uniquement**.

- **Mot de passe** : une icône œil intégrée à droite du champ permet d’afficher ou masquer le texte dans la connexion, la création de comptes et le renouvellement des mots de passe. Aucun bouton distinct ne prend de place sous le champ en mode mobile. La longueur minimale reste de 8 caractères pour les comptes secondaires.
- **Mon profil** : le petit crayon ouvre un sélecteur discret. Sept pastilles de couleur sont de nouveau disponibles pour le fond des initiales et des avatars prédéfinis. La couleur choisie est mémorisée même lorsqu’une photo personnelle est utilisée (elle redevient visible en repassant aux initiales ou à un avatar prédéfini).
- **Menu général** : un seul bouton rond « Rafraîchir » est désormais accessible directement dans l’en-tête. L’entrée correspondante a été retirée du menu général. « Réindexer » y reste accessible à l’administrateur. Rafraîchir remet à zéro navigation et filtres sans réindexer, conformément à la v0.1.45.
- **Périmètre** : aucun changement de base de données, permissions, API, documents, tags, corbeille, PWA ou compagnon natif.

**Validation** : 113 tests Python, 72 tests JavaScript et parcours visuels Chromium simulés à 1 100, 430 et 320 pixels. Le comportement sur le NAS et les navigateurs familiaux reste à confirmer.

---

# LibreGED NG v0.1.49 — Profil épuré et infobulles adaptatives

Correctif destiné à **LibreGED NG v0.1.48**.

- Les infobulles d'aide sont affichées au niveau de la fenêtre modale, hors du panneau défilant. Leur position s'adapte aux bords de l'écran, y compris en affichage mobile et au bas de la fenêtre « Comptes et accès ».
- Dans « Mon profil » du compte administrateur principal, le bloc d'explication de sécurité a été supprimé. Seule l'infobulle reste, sans modifier la politique du mot de passe serveur.
- L'avatar se modifie directement avec le petit bouton crayon superposé à sa photo. Le panneau de choix reste replié à l'ouverture. La commande « Choisir une photo » déclenche un sélecteur caché ; aucun champ natif de fichier n'est affiché.
- Les avatars prédéfinis, les initiales, les couleurs, la suppression d'une photo et l'importation de photos restent disponibles. La sauvegarde du profil reste explicite.
- Aucun changement des API, de la base SQLite, des permissions, de la sécurité des mots de passe ou des documents.

Tests : suites Python/JavaScript et rendu Chromium simulé à différentes tailles d'écran ; l'intégration sur le serveur réel reste à valider.

---

# LibreGED NG v0.1.48 — Modernisation des comptes et ergonomie

Mise à jour destinée exclusivement à **LibreGED NG v0.1.47**.

## Nouveautés de la v0.1.48

- **Interface modernisée et homogénéisée** des modales *Mon profil* et *Comptes et accès*.
- **Mot de passe visible/masqué** dans les formulaires de connexion, de création et de réinitialisation.
- **Mot de passe minimal ramené à 8 caractères** pour les comptes locaux.
- **Infobulles d’aide** en remplacement des longs textes explicatifs répétés dans l’interface.
- **Compatibilité** : profils, avatars, droits, restrictions de dossiers et sécurité locale inchangés.

---

# LibreGED NG v0.1.47 — Profils, avatars et sécurisation locale des comptes

Mise à jour destinée exclusivement à **LibreGED NG v0.1.46**.

- **Mon profil** : l'avatar et le nom affiché apparaissent dans la barre supérieure pour le compte connecté. Un clic permet de modifier le nom, les initiales, un avatar parmi douze modèles, la couleur, ou une photo personnelle. Les photos sont redimensionnées en PNG 192 × 192 dans le navigateur, puis vérifiées côté serveur (256 Ko maximum, 512 × 512 pixels maximum). Le PNG est conservé dans la base privée et accessible uniquement à son propriétaire ou à l'administrateur.
- **Autonomie des utilisateurs** : chacun peut modifier son profil et renouveler son propre mot de passe en renseignant l'ancien. La session est révoquée après le changement ; reconnexion nécessaire. Aucun SMTP, courriel ni service externe.
- **Administrateur** : création, changement de nom affiché, modification de l'identifiant, attribution des rôles lecteur/contributeur, désactivation/réactivation, photo ou avatar, réinitialisation locale du mot de passe, déverrouillage d'un compte, suppression. La modification d'un identifiant préserve les accès aux dossiers actifs et mémorisés dans la corbeille. Les opérations sensibles invalident les sessions concernées.
- **Protection** : mots de passe secondaires hachés PBKDF2-SHA256 (480 000 itérations), cinq échecs entraînent un verrouillage de quinze minutes par compte, limitation existante par adresse IP conservée, jetons CSRF, cookies HttpOnly/SameSite, profils et photos protégés par autorisations serveur. Un compte désactivé ne peut plus se connecter.
- **Administrateur principal** : toujours géré par `LIBREGED_PASSWORD` sur le serveur, sans fonctionnalité de changement depuis le navigateur, et doté d'un profil/avatar personnalisable.
- **Compatibilité** : PWA, compagnon, permissions documentaires, recherche, tags, corbeille, menus 0.1.46 et séparation Rafraîchir / Réindexer inchangés.

**Avertissement** : les connexions HTTP ne chiffrent pas les mots de passe sur le réseau local. Pour un usage familial sécurisé avec plusieurs appareils, déployer un accès HTTPS de confiance ; cette version ne met pas en place automatiquement ce service. Ne pas exposer le port 8765 à Internet.

**Migration** : sauvegarder `data/` avant l'installation, service arrêté. La table historique `access_users` reçoit des colonnes de contrôle, et une table `access_profiles` conserve les profils et les avatars, sans supprimer ni recréer les utilisateurs existants. Pour revenir en arrière, restaurer conjointement les sources et une sauvegarde cohérente de `data/`.

**Validation** : 113 tests Python, 66 tests Node.js, parcours interface Chromium avec API simulée. Essai réel sur le NAS et tous les navigateurs familiaux encore nécessaire.

---

# LibreGED NG v0.1.46 — Interface simplifiée et menus contextuels

Mise à jour de présentation uniquement sur la base v0.1.45 :

- **Menu** (barre supérieure) : rafraîchir l’affichage (RAZ), réindexer (sans RAZ, administrateur), statistiques, corbeille, journal, comptes et accès, préférences, informations.
- **Ajouter** (Bibliothèque, administrateur/contributeur) : nouveau dossier, importation de fichiers, importation d’un dossier, numérisation.
- **Actions** (fichier ou dossier sélectionné) : copier le chemin, imprimer/télécharger un fichier, afficher son dossier contenant, renommer/déplacer, couleur et accès des dossiers, corbeille selon les droits. Le clic droit est conservé.
- **Tags** : panneau replié au premier affichage ; état du panneau mémorisé par navigateur, vue liste/sphère conservée. L’animation de la sphère est interrompue lorsque les tags sont masqués.
- **Barre basse** : seule la position du document est conservée ; « Importer un dossier » est regroupé dans « Ajouter ».
- Menus accessibles au clavier, actions repérées par des mots explicites, styles adaptatifs.

La recherche, les onglets **Aperçu / Fiche document / Métadonnées**, le compagnon facultatif, les prévisualisations, les imports, les contrôles d’accès et l’indexation v0.1.45 sont conservés. Aucun changement de schéma SQLite ni de fonctionnement des API documentaires.

**Installation** : appliquer exclusivement `LibreGED_NG_correctif_v0.1.46.zip` sur v0.1.45 ; le correctif ne contient ni `data/`, ni `Documents/`, ni `Backups/`. Arrêter le service, sauvegarder les données, extraire l’archive à la racine de l’installation, redémarrer puis actualiser le navigateur avec `Ctrl+Maj+R`.

**Validation** : tests Python et JavaScript automatisés + scénario navigateur avec API simulée. Essai sur l’instance NAS/HTTPS et tous les rôles utilisateurs à confirmer sur le serveur cible.

---

# LibreGED NG v0.1.43 — Ouverture native et réinitialisation de l'affichage

## Nouveautés

- Ajout de `.xlsm` à l'ouverture native avec avertissement de sécurité sur les macros.
- Sur Windows, marquage Zone.Identifier (ZoneId=3) pour aider Office à utiliser l'Affichage protégé lorsque la politique locale le permet.
- Ajout d'un bouton global pour effacer la recherche, le filtre de tags, la sélection et les dossiers dépliés, puis actualiser la bibliothèque.
- La réindexation vide immédiatement l'ancienne prévisualisation et reconstruit l'arborescence et les tags à la fin.
- Le compagnon reste facultatif ; les deux modes copie locale et modification GED sont conservés.

## Comportement et limites

- Le bouton d'ouverture native est affiché dans la barre d'actions de prévisualisation pour les formats autorisés.
- Le mode modification de la GED reste réservé à l'administrateur dans cette version, car les rôles Lecteur et Contributeur ne disposent pas de droit de remplacement.
- Le format `.xlsm` est pris en charge avec avertissement : LibreGED n'inspecte pas les macros. Leur éventuelle exécution dépend exclusivement des paramètres de sécurité de l'application locale.
- Le bouton de réinitialisation ne réindexe pas les documents : il actualise la navigation, les tags et les filtres. La réindexation reste une action distincte.
- La réindexation vide la prévisualisation au démarrage, puis actualise l'arborescence et les tags à la fin.

## Mise à jour du serveur

Correctif destiné à LibreGED NG v0.1.42. Sauvegarder `data`, arrêter le service, décompresser le correctif dans le dossier du programme et redémarrer. Les documents, comptes et métadonnées ne sont pas migrés ni déplacés.

## Validation

Voir les résultats des tests dans le journal de livraison. L'ouverture réelle depuis les navigateurs, les associations de protocole et les politiques de macros dépendent des postes clients et doivent être testées sur les systèmes concernés.


## Installation comme application web (PWA) — v0.1.44

LibreGED NG propose un manifeste Web et des icônes d’application 192 et 512 pixels. Depuis un navigateur compatible (Vivaldi/Chromium), la page peut être ajoutée comme une application autonome, sous réserve d’une connexion HTTPS **réellement fiable** pour le système client. L’exception « accepter le risque » d’un certificat autosigné ne suffit pas pour garantir la compatibilité des PWA.

- En mode local, `http://127.0.0.1:8765/` bénéficie de la confiance spéciale accordée à l’interface de boucle locale.
- En mode serveur, installer un certificat HTTPS reconnu par les appareils (autorité privée explicitement approuvée ou certificat public pour un nom de domaine contrôlé).
- En mode réseau, le contrôle d’hôte actuel n’autorise pas les noms DNS ordinaires. Ne pas adopter un sous-domaine sans adapter et tester d’abord cette règle de sécurité.
- L’application installée reste une interface Web en ligne : elle ne fonctionne pas hors connexion et ne remplace pas le compagnon local facultatif d’ouverture des documents.
- L’installation et la désinstallation passent par le menu des applications Web du navigateur (`vivaldi://apps`).


## LibreGED NG v0.1.45 — Rafraîchissement distinct de l’indexation

Deux boutons circulaires aux fonctions clairement différentes :

- **Rafraîchir** (barre supérieure) : efface les recherches et filtres, revient à la racine, referme les branches, vide la sélection et la prévisualisation puis recharge l’affichage. N’effectue pas d’indexation.
- **Réindexer** (barre Bibliothèque, administrateur uniquement) : lance ou suit l’indexation sans faire perdre le dossier ouvert, les branches dépliées, la sélection, les filtres ou le défilement dans l’arborescence.

L’indexation automatique déclenchée après un dépôt conserve également le dossier de destination ouvert et le repérage du fichier. À la fin de l’indexation, les tags, les listes et les résultats de recherche sont resynchronisés. Si le fichier actuellement sélectionné a été modifié, son aperçu est rechargé ; s’il a disparu, seule sa sélection et son ancien aperçu sont retirés.

Cette évolution concerne les modes autonome et serveur. Les paramètres de sécurité, les comptes et les données documentaires ne changent pas.

## Restauration intégrée et basculement réversible (alpha5)

Dans **Sauvegarde et restauration → Restauration**, choisissez une archive dans l’historique, importez un ZIP/LGBAK (4 Gio maximum) ou indiquez son chemin absolu sur le serveur. Saisissez son mot de passe si nécessaire, vérifiez l’intégrité et indiquez un nouveau dossier inexistant dont le parent existe. Choisissez un disque local suffisamment spacieux : le nouveau dossier contient à la fois `Documents` et `data` (SQLite ne doit pas être placé sur un partage SMB/NFS).

- **Créer une nouvelle bibliothèque** : restaure les données sans modifier le profil actif.
- **Restaurer et remplacer la bibliothèque active** : crée une copie restaurée, puis la met en service à la même adresse. C’est un remplacement logique, pas un écrasement des anciens dossiers. Ce mode est disponible avec `DEMARRAGE_LOCAL` et un profil installé sans `--root` imposé ; le mode réseau doit avoir été configuré par l’assistant. Le lanceur serveur historique conserve la restauration sans activation.

Fermez les documents ouverts dans le Companion et stoppez toute écriture externe sur le NAS avant de confirmer le remplacement. Une fois la copie préparée, le moteur suspend les nouveaux accès, attend les requêtes en cours et crée puis vérifie une archive de sécurité dans le dossier de sauvegarde actuel. Elle respecte la protection actuelle : si le chiffrement est actif, déverrouillez-le avant le remplacement. Aucun retour silencieux au ZIP clair. La sauvegarde de sécurité est exclue de la rotation automatique. Prévoyez l’espace pour la copie restaurée, la sauvegarde de sécurité et les fichiers temporaires.

Le moteur initialise le profil candidat avant de publier atomiquement le fichier `active-library.json` dans le **profil de lancement initial**. Le serveur HTTP(S) conserve son adresse et son port ; les sessions, jetons CSRF et tickets Companion ne sont pas réutilisés. Les comptes secondaires et les droits sont ceux de la sauvegarde, mais le mot de passe admin et la configuration réseau/HTTPS actuels sont conservés. Le navigateur qui a demandé le basculement se recharge ; en réseau, reconnectez-vous. Les réglages de sauvegarde récupérés sont conservés avec planification désactivée. Vérifiez le chiffrement et la destination avant de la réactiver.

Au prochain démarrage, utilisez exactement le même lanceur et le même `--data` initial, sans `--root`. Ne déplacez pas le profil initial ni le dossier restauré. Les versions antérieures à l’alpha5 ignorent le sélecteur : ne rétrogradez pas sans vérifier quelle bibliothèque vous ouvrez. Le fichier de sélection n’est pas inclus dans les archives documentaires. Une erreur de sauvegarde, d’initialisation ou de publication du sélecteur avant validation laisse la bibliothèque précédente active. La copie restaurée peut rester sur disque ; choisissez un nouveau dossier pour réessayer.

L’onglet Restauration indique le profil précédent et la dernière archive de sécurité. Vous pouvez sélectionner cette archive pour restaurer à nouveau. Si le moteur ne démarre plus après un basculement, arrêtez-le, ouvrez `RECUPERATION.sh` (Linux), `RECUPERATION.command` (macOS) ou `RECUPERATION.bat` (Windows), sélectionnez le profil de lancement initial et choisissez **Réactiver le profil précédent**. Le moteur doit être arrêté ; la base précédente est vérifiée et le sélecteur est modifié sans supprimer de documents. Au prochain démarrage, les anciens comptes, mots de passe et réglages seront réactivés. Cette opération requiert un sélecteur lisible et un profil précédent disponible. Le raccourci système définitif reste à intégrer aux installateurs.

Les tests natifs Windows/macOS, le remplacement physique en conservant exactement le chemin NAS et l’intégration d’un mécanisme de sélection de dossiers séparés pour documents et données restent ouverts. N’utilisez pas cette alpha sur votre bibliothèque de production.

Installation Server en console et graphique : [SERVER.md](SERVER.md). Guide anglais : [SERVER_EN.md](SERVER_EN.md). Le service Windows natif reste à intégrer.
