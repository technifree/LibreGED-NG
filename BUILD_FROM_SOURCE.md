# Reconstruction / Rebuilding LibreGED NG

## Français

Le code de LibreGED NG est sous MIT. Les bibliothèques conservent leurs licences.
Pystray (LGPL v3) est utilisé pour la zone de notification Windows et le repli X11.
Vous pouvez modifier cette bibliothèque et reconstruire LibreGED NG, y compris
pour déboguer les modifications de la bibliothèque. Aucune restriction supplémentaire
à ces droits n'est imposée par LibreGED NG.

1. Récupérer le commit exact de la distribution publiée (ne pas utiliser une branche mobile).
2. Sur le système et l'architecture correspondants, installer la version de Python et
   les prérequis système indiqués par les workflows `.github/workflows/*-build.yml`.
3. Créer un environnement virtuel et utiliser son interpréteur pour toutes les commandes.
   Installer les versions exactes consignées dans `legal/build-inventory.json`.
   Les dépendances normales sont décrites dans `packaging/requirements-build.txt`.
4. Pour modifier Pystray, extraire son archive source correspondante, modifier le code,
   puis installer ce dossier avec `python -m pip install --no-deps /chemin/vers/pystray`.
5. Exécuter `python packaging/build.py` puis les commandes d'empaquetage et de recette
   du workflow correspondant. Les exécutables reconstruits ne sont pas signés par Technifree.
   Tester sur un profil neuf et ne jamais remplacer une bibliothèque en production pour un essai.

## English

LibreGED NG uses MIT; third-party libraries retain their own licenses. Pystray
(LGPL v3) provides the Windows tray and the Linux X11 fallback. You may modify
that library, rebuild the application and reverse engineer it to debug library
modifications; LibreGED NG imposes no additional restrictions on those rights.

Check out the exact published source commit. Use the OS, architecture, Python
version and prerequisites from `.github/workflows/*-build.yml`. Create a virtual
environment and install the exact versions recorded in `legal/build-inventory.json`.
For a modified Pystray, unpack the matching source archive, edit it and run
`python -m pip install --no-deps /path/to/pystray`. Run `python packaging/build.py`
and the relevant packaging and smoke-test commands from the workflow. Rebuilt
executables are not signed by Technifree. Test with a fresh profile.

## Release gate / Contrôle avant diffusion

This procedure is a reconstruction starting point, not a proof of LGPL compliance
or bit-for-bit reproducibility. Before binary publication, retain the exact
corresponding source and applicable licenses, verify rebuilding with a modified
Pystray, and review all other native libraries, installer and AppImage runtime.
The evidence scripts do not approve redistribution. The source archive must be
made available alongside binaries where required, not only in expiring CI artifacts.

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

For the Windows official build, use `packaging/requirements-windows-release.txt`
and Python 3.13.17 x64. The original Pystray source archive is in
`packaging/third_party/pystray/`. For a private modified-library rebuild, adjust
the verification in `packaging/windows_source_notice.py` to use your own
corresponding source archive (or omit the official source collection call in
`packaging/build.py`). Do not claim that a modified library matches the official
archive. The MIT build code may be modified freely.
