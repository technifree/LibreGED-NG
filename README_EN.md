# LibreGED NG 1.0.1

**Your documents, on your own terms.**

Free and open-source document management for a personal computer or private network. Organize, search, preview and share documents without a subscription or mandatory cloud service.

[Français](README.md) · [GitHub downloads](https://github.com/technifree/LibreGED-NG/releases/tag/v1.0.1) · [Report an issue](https://github.com/technifree/LibreGED-NG/issues)

## Download

| System | Edition | File to choose |
|---|---|---|
| Windows x64 | Installer | `*-windows-x64-setup.exe` |
| Windows x64 | Portable | `*-windows-x64-portable.zip` |
| Windows x64 | Server | `*-windows-x64-server.zip` |
| Linux x86_64 | Installed / server | `libreged-ng_1.0.1_amd64.deb` |
| Linux x86_64 | No installation | `*-x86_64.AppImage` |
| Linux x86_64 | Portable | `*-linux-x86_64-portable.tar.gz` |
| Intel macOS | Installer | `*-macos-x86_64.dmg` |
| Intel macOS | Portable | `*-macos-x86_64-portable.zip` |

**Availability:** only assets listed on the [release page](https://github.com/technifree/LibreGED-NG/releases/tag/v1.0.1) are downloadable. Linux passed CI and portable startup was validated on LMDE; publication is subject to redistribution checks. Native Apple Silicon is postponed; Rosetta is untested. Intel Mac packages are not notarized and full physical testing is pending.

## Choose a mode

- **Standalone:** install or open the program, choose a document folder and work offline.
- **Portable:** extract the entire archive and keep the program, marker and data together.
- **Private network:** one engine on a server, browser access over HTTPS. Documents may reside on a NAS; SQLite stays local to the server.

## Documentation

| Guide | English | Français |
|---|---|---|
| Installation | [Read](INSTALLATION_EN.md) | [Lire](INSTALLATION.md) |
| User guide | [Read](USER_GUIDE.md) | [Lire](GUIDE_UTILISATEUR.md) |
| Administration and server | [Read](ADMINISTRATION_EN.md) | [Lire](ADMINISTRATION.md) |

Additional references (some sections are historical): [Companion (French)](GUIDE_COMPANION.md), [Backups](GUIDE_SAUVEGARDE_EN.md), [Server](SERVER_EN.md), [Security](SECURITY.md), [Build from source](BUILD_FROM_SOURCE.md), [Third-party notices](THIRD_PARTY_NOTICES.md).

## Important information

Standalone packages do not require Python; remote Companion has separate prerequisites. Windows requires the x64 Visual C++ runtime. Do not expose the server directly to the Internet. HTTPS requires an administrator-provided trusted certificate. Encrypted scheduled backups must be unlocked after restart. Test restoration before production migration. Windows and macOS services have CI coverage but lack full physical testing.

Code is under the [MIT license](LICENSE). Third-party components retain their own licenses; consult notices and redistribution materials accompanying relevant binaries. No support guarantee or security certification.
