# RC1 : décision de publication / release gate

Base alpha4 : 082a5ca. Keep the existing production library untouched. Private CI artifacts only until approval.

- [ ] Verify RC1 source tests and all four native CI builds; inspect actual service lifecycle steps and SHA-256 files.
- [ ] Test fresh Desktop install/uninstall and portable relocation on available Linux and Windows systems; retain data.
- [ ] Test Linux Server CLI and optional GUI profile setup, systemd lifecycle and trusted HTTPS; verify NAS outage on disposable storage. Check Windows SCM and macOS launchd where hardware is available; mark CI-only platforms experimental.
- [ ] Confirm backup/restore, encrypted unlock after restart and no plaintext fallback; test migration on copies only.
- [ ] MIT selected by maintainer; verify copyright attribution (currently LibreGED NG contributors), Companion coverage, rights to icons/assets and every bundled third-party component; review redistribution notices. Do not publish without approval.
- [ ] Record exact build dependencies and runner versions; review signing/notarization and clearly mark unsigned artifacts. Do not instruct users to disable OS protections.
- [ ] Review French/English guides and publish a private vulnerability reporting channel.
- [ ] Review sources/artifacts for secrets and personal documents; inspect SHA-256 and final artifact inventory. Approve public visibility and release explicitly.

Known limitations: no automatic TLS issuance/renewal, manual unlock of encrypted scheduled backup after restart, Linux-only mount guard (not continuous), no new graphical system-service installer, macOS non-notarized and physical validation unavailable. Do not present CI-only support as fully validated.
