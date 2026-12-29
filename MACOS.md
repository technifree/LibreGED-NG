# LibreGED NG 1.0.0-rc1 — macOS (candidat)

> RC1 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

Deux constructions natives séparées : Intel x86_64 et Apple Silicon arm64. Le workflow `LibreGED NG - macOS` exécute les tests ciblés, compile le bundle `.app` avec Python et Tcl/Tk intégrés, vérifie les ressources et le démarrage du moteur, vérifie la signature ad hoc et fabrique un DMG ainsi qu'un ZIP portable. Aucune GitHub Release automatique. Les runners macOS privés consomment des minutes de compilation ; le workflow est manuel ou lancé sur la branche de développement indiquée.

- Desktop : DMG, glisser `LibreGED NG.app` dans Applications puis ouvrir. Profil : `~/Library/Application Support/LibreGED-NG` ; documents ailleurs, selon le choix de l'utilisateur.
- Portable : ZIP, extraire intégralement, ouvrir `LibreGED NG Portable.app`. Le fichier marqueur et les dossiers doivent rester ensemble. Le bundle portable utilise un identifiant LaunchServices distinct. Voir PORTABLE.md.
- Ce candidat utilise le navigateur habituel et un contrôleur graphique visible, sans fenêtre dédiée ni menu natif dans la barre des menus. Le canal local réactive le contrôleur existant. Ne pas assimiler cette étape à la recette macOS complète.
- Le Companion intégré permet une ouverture locale sans installation distincte ; associations système, LibreOffice facultatif et gestion des permissions restent à tester.
- Signature ad hoc uniquement : pas de Developer ID ni notarisation Apple. Gatekeeper et App Translocation peuvent bloquer les fichiers téléchargés ; ne pas désactiver ces protections. La distribution grand public simple et sûre exige une étape signature/notarisation et tests sur un Mac réel.

## Construction native (développeur)

Utiliser Python 3.13 natif, avec `tkinter` fonctionnel. `python -m pip install -r packaging/requirements-build.txt`, puis `python packaging/build.py` et `python packaging/build_macos.py`. Les artefacts sont dans `dist/macos-packages`. Les architectures et versions minimales de macOS sont à confirmer par la recette ; aucun universal2 annoncé.

## Recette sur le MacBook

Vérifier le DMG, installation et démarrage graphique, choix de la bibliothèque, indexation, prévisualisation, tags, Companion, sauvegarde chiffrée et récupération, fermeture propre du contrôleur, seconde ouverture, fonctionnement hors réseau. Tester le ZIP portable dans un nouveau dossier, quitter, déplacer le dossier entier et relancer sans reconfigurer. Vérifier la réutilisation des métadonnées et la séparation des profils Desktop/Portable. Ne pas utiliser une bibliothèque de production. Vérifier les permissions de lecture/écriture des volumes externes.

## English
Native Intel and arm64 test packages (DMG and portable ZIP), built on separate runners. Use the regular browser and visible graphical controller; native macOS menu/application window still pending. Test builds are ad-hoc signed, not notarized. Do not disable Gatekeeper. Keep user documents outside the installed app; the portable archive must be extracted as a whole. Server deployment is a later milestone.
