# LibreGED NG 1.0.1 — Installation

[Français](INSTALLATION.md) · [Home](README_EN.md) · [User guide](USER_GUIDE.md) · [Administration](ADMINISTRATION_EN.md)

LibreGED NG manages personal or shared documents on your computer or private network. No cloud account or subscription is required.

## 1. Choose a download

Open the [1.0.1 release page](https://github.com/technifree/LibreGED-NG/releases/tag/v1.0.1). Only files actually listed under Assets are available. The following names identify the planned packages; a missing file has not yet been released.

| System | Installed edition | Portable |
|---|---|---|
| Windows 10/11 x64 | `LibreGED-NG-1.0.1-windows-x64-setup.exe` | `LibreGED-NG-1.0.1-windows-x64-portable.zip` |
| Linux x86_64 | `libreged-ng_1.0.1_amd64.deb` or `LibreGED-NG-1.0.1-x86_64.AppImage` | `LibreGED-NG-1.0.1-linux-x86_64-portable.tar.gz` |
| Intel macOS | `LibreGED-NG-1.0.1-macos-x86_64.dmg` | `LibreGED-NG-1.0.1-macos-x86_64-portable.zip` |

Native Apple Silicon builds are postponed; Rosetta compatibility is untested. Windows ARM and Linux ARM are not offered. Minimum macOS versions have not been established by full physical testing.

For shared hosting, use the Linux DEB or `LibreGED-NG-1.0.1-windows-x64-server.zip`. Intel macOS launchd setup is an advanced procedure requiring target-machine testing. See the [administration guide](ADMINISTRATION_EN.md). Do not choose Source code archives for ordinary installation.

## 2. Windows

1. Check that Windows is x64 in Settings → System → About.
2. If required, install the [Microsoft Visual C++ v14 x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). Administrator rights may be needed.
3. Download and open the EXE, then follow the per-user installer.
4. Open LibreGED NG from Start. The Recovery shortcut is available when the engine is stopped.

Python is not required. If Windows blocks the download, verify its origin and checksum; do not disable system protections.

## 3. Linux

The x86_64 packages were built on Ubuntu 22.04 (glibc 2.35). Compatible system libraries, including libstdc++ and libgcc, are required. The DEB targets compatible Debian, Ubuntu and derivative distributions; not all distributions have been tested.

### DEB (recommended for permanent installation)

Open the `.deb` with your package manager and choose Install. Alternatively, open a terminal in the download folder:

```sh
sudo apt install ./libreged-ng_1.0.1_amd64.deb
```

Launch LibreGED NG from the applications menu. The DEB also supplies recovery and server commands. No network service is enabled automatically.

### AppImage (no application installation)

Allow execution in file properties, then open the AppImage. Alternatively:

```sh
chmod +x LibreGED-NG-1.0.1-x86_64.AppImage
./LibreGED-NG-1.0.1-x86_64.AppImage
```

If FUSE is unavailable, try `./LibreGED-NG-1.0.1-x86_64.AppImage --appimage-extract-and-run`. The standalone AppImage and DEB share the default profile; quit before switching. Python is not required.

## 4. Intel macOS

Check Apple menu → About This Mac for an Intel processor. Open the DMG, drag `LibreGED NG.app` to Applications, then open it. The system browser and graphical controller are used.

The app is ad-hoc signed, not Apple-notarized. Gatekeeper may block it; do not disable protections. Contact the maintainer if it remains blocked. Full physical Mac testing is pending.

## 5. Portable edition (all three systems)

Extract the **entire** archive to a writable local folder. Do not launch inside an archive viewer. Keep the application, `LibreGED.portable`, `Data`, `Documents` and `Sauvegardes` together; on Windows also retain `_internal`.

- Windows: open `LibreGED.exe`.
- Linux: open the AppImage, allowing execution if necessary.
- Mac: open `LibreGED NG Portable.app` in the extracted folder; do not move the app alone into Applications.

Choose standalone mode and the proposed Documents folder. Quit the engine and Companion before moving the entire folder or ejecting the drive. Paths outside the portable folder remain absolute. Portable does not mean trace-free or encrypted; keep independent backups. Cross-OS migration, FAT/exFAT and network filesystems are not validated. Do not use portable as a system service.

## 6. First launch

Choose standalone/local mode and an accessible document folder. Start with copies of a few non-critical files. LibreGED indexes the library and opens in a browser or application window. Standalone access is local and works offline; protect your OS account.

To join an existing network library, no LibreGED installation is required on the client. Open the administrator's HTTPS address and sign in. Never bypass certificate warnings.

## 7. Updates, removal and troubleshooting

Back up the library and test restoration. Quit LibreGED and Companion before replacing the program. Never delete the profile or documents to fix a startup error. Installed profiles are separate from program files: Linux `$XDG_DATA_HOME/LibreGED-NG` or `~/.local/share/LibreGED-NG`, Windows `%LOCALAPPDATA%\LibreGED-NG`, macOS `~/Library/Application Support/LibreGED-NG`. For portable, retain the whole folder.

If the library is unavailable, stop LibreGED and check the drive, mount and permissions. Never substitute an empty directory for a missing NAS. If closing the window leaves the engine running, open its controller or tray icon and choose Quit.

Compare the downloaded file's SHA-256 with its published `.sha256` file (Linux: `sha256sum -c filename.sha256`; macOS: `shasum -a 256 -c filename.sha256`; Windows PowerShell: `Get-FileHash -Algorithm SHA256 file-path`). Run commands in the appropriate directory. Checksums check integrity, not publisher signatures.

[Next: using LibreGED NG](USER_GUIDE.md).
