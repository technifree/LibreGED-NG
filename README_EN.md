# LibreGED NG 1.0.0-rc1

Local and private-network document management without a mandatory cloud service. This is a test release candidate, not a stable release. [Français](README.md)

| Edition | Linux x86_64 | Windows x64 | macOS Intel / Apple Silicon |
|---|---|---|---|
| Desktop | DEB / AppImage | EXE | DMG |
| Portable | tar.gz | ZIP | ZIP |
| Server | DEB + systemd | Server ZIP + SCM | installed APP + launchd |

Desktop: install and choose a document folder in the first-run wizard. Portable: extract the complete archive to a writable folder and keep the marker, program and data together. Server: use the CLI or graphical profile wizard, then install the system service separately as described in the administrator guide. Never register the portable executable as a system service.

- [User guide](USER_GUIDE.md)
- [Server installation and administration](SERVER_EN.md)
- [Backup and recovery](GUIDE_SAUVEGARDE_EN.md)
- [Security](SECURITY.md), [release notes](RELEASE_1.0.0-rc1.md), [release checklist](RELEASE_CHECKLIST.md)

Prior versions have undergone Linux Desktop/systemd and Windows Desktop user testing. Windows/macOS services and macOS distributions have prior CI validation, not full physical testing. macOS apps are not notarized. TLS certificates must be provided and trusted by clients. Encrypted scheduled backups require manual unlock after restart. Runtime NAS guarding is Linux-specific and is not a continuous watchdog. Do not expose the server directly to the Internet. Back up and test restoration before migrating production data.

CI creates private test artifacts only.

LibreGED NG source license: [MIT](LICENSE) (SPDX: MIT). Third-party components retain their own licenses. Redistribution notices and asset rights must be reviewed before public distribution.
