# LibreGED NG 0.6.0 — Consolidation / consolidation release

## Français

Version de référence interne issue de l’alpha6.3 validée sous LMDE. Aucun changement fonctionnel, de schéma SQLite, de format ZIP/LGBAK ou de protocole Companion. Ce paquet source n’est pas encore un installateur grand public.

### Mise à jour

1. Vérifier une sauvegarde récente et conserver son mot de passe hors de LibreGED.
2. Terminer les éditions Companion et arrêter complètement le moteur.
3. Extraire cette archive dans un nouveau dossier, sans écraser les anciennes sources ni les données.
4. Relancer avec le même lanceur, profil de lancement (`--data`) et port. Ne pas pointer directement vers un profil restauré si un basculement a été mémorisé.
5. Vérifier documents, comptes, paramètres et historique. Déverrouiller la protection si nécessaire, puis tester une sauvegarde et une restauration dans une bibliothèque distincte.

Ne pas utiliser le NAS de production pour cette recette. Garder SQLite sur un disque local. Ne jamais démarrer simultanément deux moteurs sur le même profil.

### Dépendances et limites

- Python récent (3.10+ recommandé pour le Companion), Tkinter pour les fenêtres natives, cryptography pour les archives chiffrées uniquement. Préférer les paquets maintenus par le système. LibreOffice et outils d’extraction/numérisation facultatifs. Node et pytest/Pillow sont des dépendances de test.
- Après redémarrage, la planification chiffrée attend un déverrouillage. Aucun repli automatique vers une archive non chiffrée.
- Les fichiers temporaires en clair sont dans des répertoires privés et nettoyés en fonctionnement normal. Un arrêt brutal peut laisser des traces ; utiliser un volume temporaire protégé/chiffré. Pas de garantie d’effacement physique. Durcissement à poursuivre.
- Le remplacement de bibliothèque est logique et réversible, sans écrasement des originaux. Prévoir l’espace disque nécessaire. Le mode historique ne permet pas le basculement intégré.
- Les validations natives Windows/macOS, le déploiement NAS réel, l’automatisation HTTPS, le stockage persistant du secret et l’audit de sécurité indépendant restent ouverts. La validation LMDE ne vaut pas certification de sécurité.

## English

Internal consolidation of alpha6.3 validated on LMDE. No new feature, SQLite schema, ZIP/LGBAK format or Companion protocol change. This source package is not yet a public end-user installer.

### Upgrade

1. Verify a recent backup and keep its encryption password outside LibreGED.
2. Finish Companion editing sessions and stop the server.
3. Extract into a new directory without overwriting existing sources or data.
4. Restart with the same launcher, launch profile (`--data`) and port. If a library switch was recorded, do not point directly at the restored profile.
5. Check documents, accounts, preferences and history. Unlock encryption if enabled, then test backup and restore to a separate library.

Do not use the production NAS for acceptance testing. Keep SQLite on local storage. Never run two engines against one profile.

### Dependencies and remaining limitations

- Recent Python (3.10+ recommended for Companion), Tkinter for native windows, cryptography for encrypted backups only. Use maintained OS packages. LibreOffice, extraction and scanning tools are optional. Node and pytest/Pillow are test dependencies.
- After restart, encrypted scheduled backups wait for manual unlock; no fallback to plaintext ZIP.
- Plaintext temporary files are kept in private directories and normally removed. A crash can leave remnants; use protected/encrypted temporary storage. No physical secure-erasure guarantee. Further hardening is pending.
- Library switching is logical and reversible; originals are not overwritten. Allow sufficient disk space. Legacy launch mode does not support integrated activation.
- Native Windows/macOS, production NAS migration, HTTPS automation, persistent secret handling and independent security audit are pending. LMDE acceptance does not constitute a security certification.

Documentation: README.md, GUIDE_SAUVEGARDE.md, GUIDE_SAUVEGARDE_EN.md, GUIDE_RESEAU.md, GUIDE_COMPANION.md, FORMAT_SAUVEGARDE.md.
