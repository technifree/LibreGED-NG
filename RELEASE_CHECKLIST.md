# 1.0.0 : décision de publication / release gate

Base RC1 : 1240e2c. Keep the existing production library untouched. Private CI artifacts only until approval.

- [ ] Verify final source tests and all four native CI builds; inspect actual service lifecycle steps and SHA-256 files.
- [ ] Test fresh Desktop install/uninstall and portable relocation on available Linux and Windows systems; retain data.
- [ ] Test Linux Server CLI and optional GUI profile setup, systemd lifecycle and trusted HTTPS; verify NAS outage on disposable storage. Check Windows SCM and macOS launchd where hardware is available; mark CI-only platforms experimental.
- [ ] Confirm backup/restore, encrypted unlock after restart and no plaintext fallback; test migration on copies only.
- [ ] MIT selected by maintainer; verify copyright attribution (currently LibreGED NG contributors), Companion coverage, rights to icons/assets and every bundled third-party component; review redistribution notices. Do not publish without approval.
- [ ] Record exact build dependencies and runner versions; review signing/notarization and clearly mark unsigned artifacts. Do not instruct users to disable OS protections.
- [ ] Review French/English guides and publish a private vulnerability reporting channel.
- [ ] Review sources/artifacts for secrets and personal documents; inspect SHA-256 and final artifact inventory. Approve public visibility and release explicitly.

Known limitations: no automatic TLS issuance/renewal, manual unlock of encrypted scheduled backup after restart, Linux-only mount guard (not continuous), no new graphical system-service installer, macOS non-notarized and physical validation unavailable. Do not present CI-only support as fully validated.

## Final package verification

Download the original artifacts of the exact approved final commit into a fresh directory, never repackage an extracted or tested portable folder. Run `python3 packaging/verify_release.py /PATH/TO/ARTIFACTS`. The four `LibreGED-NG-Legal-*` artifacts contain build inventories, available license texts and a frozen bundle file list for redistribution review. These are review evidence, not release packages. Compare them against the actual components; native libraries, installer/bootstrap runtimes, and artwork rights need separate review. Do not equate SHA-256 integrity with authenticity or legal compliance.

Télécharger uniquement les artefacts du commit final approuvé dans un dossier neuf. `python3 packaging/verify_release.py /CHEMIN/ARTEFACTS` vérifie les dix paquets, leurs empreintes SHA256 et l'état initial des archives Portable. Les quatre artefacts `LibreGED-NG-Legal-*` servent à la revue des licences et ne sont pas des distributions à publier. La vérification ne remplace ni l'audit de sécurité ni l'autorisation de redistribution.
