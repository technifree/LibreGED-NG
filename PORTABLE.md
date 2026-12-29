# LibreGED NG Portable — candidat 1.0.0

> 1.0.0 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

**Extraire l'archive entière**, dans un dossier accessible en écriture. Ne pas lancer depuis le gestionnaire d'archives ou une image disque en lecture seule. Le fichier `LibreGED.portable` identifie le mode portable. Conserver ce fichier à côté du programme, ainsi que `Data`, `Documents` et `Sauvegardes`.

- Windows x64 : double-cliquer sur `LibreGED.exe` (ne pas lancer le moteur console `LibreGED-NG.exe`). Conserver `_internal` à côté des exécutables.
- Linux : double-cliquer sur l'AppImage ; si nécessaire autoriser son exécution dans les propriétés du fichier. Le paquet `.tar.gz` contient l'AppImage et son marqueur. L'AppImage distribuée seule reste compatible avec le profil installé habituel.
- macOS : extraire avec Utilitaire d'archive, puis ouvrir `LibreGED NG Portable.app` depuis le dossier extrait. Ne pas glisser l'application seule dans Applications. Candidat non notarisé : Gatekeeper peut refuser son ouverture. Ne pas désactiver les protections système. Le contrôleur graphique et le navigateur système sont utilisés à ce stade.

Au premier lancement, choisir **mode autonome** et le dossier `Documents` proposé. Ce dossier et les sauvegardes internes sont repérés relativement au marqueur, y compris les bibliothèques restaurées dans ce même ensemble. Les chemins explicitement choisis hors du dossier portable restent absolus : ils ne deviennent pas transportables. Le mode serveur ne fait pas partie de cette édition.

Quitter LibreGED depuis son menu ou son contrôleur, vérifier qu'aucune modification native n'est en attente, puis éjecter le support. Ne pas copier un profil en cours d'utilisation. Déplacer le dossier complet, pas seulement le programme. Une version portable ne réutilise pas automatiquement la base du mode installé. Les deux modes peuvent démarrer indépendamment (si le port habituel est occupé, un autre port local est choisi). Le profil du navigateur dédié est dans `Data` si le système le permet ; préférences d'interface locales au navigateur/origine, cookies et clés propres au système peuvent ne pas suivre lors d'un changement d'ordinateur ou de port. Les fichiers documentaires, métadonnées et réglages persistés côté moteur sont l'objet du test de déplacement. Pas de garantie de zéro trace dans l'OS ou le navigateur ; le portable n'est pas un coffre-fort. Les documents ne sont pas chiffrés par défaut ; utiliser un support chiffré et des sauvegardes indépendantes.

Les paquets restent propres à l'OS et à l'architecture. La migration de la bibliothèque entre OS différents nécessite une recette distincte, notamment pour les noms de fichiers, les clés du navigateur et les permissions. Les volumes réseau, FAT/exFAT et le retrait brutal ne sont pas validés. Préférer un système de fichiers local fiable avec verrouillage et permissions. Garder une sauvegarde indépendante avant toute mise à jour ; les chemins portables écrits par cette version ne sont pas compris par les anciennes versions.

## Portable edition (English)
Extract the entire archive to a writable folder. Keep `LibreGED.portable`, the application/runtime and `Data`, `Documents`, `Sauvegardes` together. Launch `LibreGED.exe` on Windows, the AppImage on Linux, or `LibreGED NG Portable.app` on macOS. Choose standalone/local mode and the proposed Documents folder. Quit before moving or ejecting the drive. Paths within the portable folder are relative; external paths remain absolute. Browser preferences, system traces, filesystem support and moving across OSes have separate limitations. macOS test build is not notarized, uses the system browser/controller, and may be blocked by Gatekeeper. Never disable OS protections. Keep independent backups. Do not mix with older application versions or copy an active profile.

## Windows 1.0.1 — runtime prerequisite / Prérequis

Windows 10/11 x64 and compatible Windows Server require the Microsoft Visual C++
v14 Redistributable (x64), installed centrally. Install the supported version
from https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/
if missing. The UCRT is a Windows component. No app-local UCRT or VC runtime
DLLs are intentionally distributed. Installation of this system prerequisite
may require administrator rights; subsequent use is offline.

Windows 10/11 x64 et Windows Server compatibles : installer si nécessaire le
redistribuable Microsoft Visual C++ v14 x64 depuis la page officielle ci-dessus.
Cette opération peut nécessiter un administrateur. LibreGED NG fonctionne ensuite
hors connexion. Python n'est pas nécessaire sur le poste utilisateur.
