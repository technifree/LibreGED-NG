# Backup and restore — LibreGED NG 0.6.0

Development version: use a test library, not production data. A backup is only useful if recovery has been tested.

## Select protection

Regular `.zip` backups contain unencrypted documents and metadata; SHA-256 and SQLite checks detect accidental damage, not malicious replacement of the manifest. Store them in a protected location. Encrypted `.lgbak` backups protect the complete ZIP (including filenames and manifest) using authenticated AES-256-GCM. Choose a long, unique passphrase of at least 12 characters. It is separate from the administrator's password. There is no password recovery: store it securely, separately from your backups.

Encryption requires Python `cryptography`. On Debian/Ubuntu/LMDE, check and install if needed:

```sh
python3 -c "from cryptography.hazmat.primitives.ciphers.aead import AESGCM; print('OK')"
sudo apt install python3-cryptography
```

On Windows/macOS use a suitable Python environment and `python -m pip install -r requirements-crypto.txt` (or `python3`; use a virtual environment if required). Ordinary ZIP backups do not require this optional package. After installation, all backup operations work offline.

## Back up from LibreGED

As administrator, open **Backup and restore** from the main menu. To change the default destination, open **Backup settings** and choose an absolute backup directory separate from the documents and profile. In network mode the path is on the server. Keep that folder private. Under **Backup settings → Backup protection**, optionally enable **Encrypt all new backups (AES-256)**, enter and confirm the passphrase and click **Save settings**. A network server must use HTTPS to receive the backup password; standalone mode uses the local loopback connection. Return to the home screen and click **Back up now**. If protection is locked, the amber **Unlock and back up** button prompts for the passphrase in the same window and starts the encrypted backup after validation. This uses the saved settings without changing them. The resulting archive appears in the history. Existing unencrypted ZIPs are not retroactively encrypted. To change the password for future backups, select the explicit change option and confirm the new password. Older archives still require their original password.

## Automatic backups

Open **Automatic backup** from the home screen, enable scheduling, choose daily, every Monday or the first day of each month, the server's local time and the automatic retention count (0 = all), then save the settings. LibreGED must be running. The backup password is held only in the running process; the settings file contains a salted password verifier, not a recoverable password or decryption key. After each restart, encrypted scheduling remains locked until the administrator selects **Unlock protection** on the home screen and enters the passphrase again, or uses **Unlock and back up** to also start a manual backup. The most recent missed occurrence is then caught up. A wrong password is rejected; there is no fallback to plaintext. Unattended encrypted startup after a reboot remains a future task. The next occurrence is not retried indefinitely after an error.

Rotation only affects verified automatic backups created by this profile in the current directory and of the same type. Manual backups, unknown or damaged files, imported history and archives no longer verifiable with the current password are preserved. The actual number of archives may exceed the retention count.

## Independent backup and recovery assistant

Stop all LibreGED instances using the library, close open Companion/office documents and stop direct NAS writes. From the source directory run `python3 sauvegarde.py --gui --data /path/to/profile` (use `python` on Windows if necessary). Confirm the profile and document paths. For a new offline backup, select encryption if desired (the preference is preselected for an encrypted profile), enter and confirm the password and choose a new destination outside both paths.

To verify or restore, select a `.zip` or `.lgbak` file. Encrypted archives prompt for the password. All encrypted records must authenticate before the internal ZIP and SQLite are checked. Wrong passwords, modified archives and existing restore destinations are rejected. Restore to a new recovery folder; it contains `Documents` and `data`. To open a restored standalone profile:

```sh
./DEMARRAGE_LOCAL.sh --data /path/to/recovery/data --port 8768
```

For network profiles, check TLS settings and paths before starting. Do not start two servers on the same port.

## What is included

Documents, empty folders, SQLite metadata/accounts/permissions/avatars, trash, document versions, profile, and existing backup schedule settings and history. History is a record of prior operations, not a copy of previous backup files. Restoring preserves the frequency, time, retention and encryption preference but disables automatic jobs and resets the backup destination to a new profile-specific path. Imported history is marked and cannot trigger deletion of the original archives. Reconfigure the destination and unlock/re-enable scheduling explicitly.

TLS private keys and certificates, logs, caches, browser preferences, Companion preferences and historic passwords supplied through environment variables are excluded. Save TLS keys separately with restricted permissions. Verifiable alpha1/alpha2 ZIPs remain readable; older archives without an integrity manifest are not supported.

## Administrator command line

```sh
python3 sauvegarde.py --root /docs --data /profile --out /backups/backup.zip
python3 sauvegarde.py --encrypt --root /docs --data /profile --out /backups/backup.lgbak
python3 sauvegarde.py --verify /backups/backup.lgbak
python3 sauvegarde.py --restore /backups/backup.lgbak --root /recovery/Documents --data /recovery/data
```

Encrypted operations prompt for the password without echo; there is no password argument. Use `--encrypt` explicitly when creating a protected archive. To reconfigure a network profile during restore, supply `--hostname`, `--https-cert`, `--https-key` and `--port` together.

## Limitations

- Integrated backups temporarily suspend LibreGED writes. Reads remain available, although some operations may wait for a lock. Stop external writers on the NAS. This is not a storage snapshot.
- Encryption/decryption and SQLite verification use plaintext temporary files in private system temporary directories. Normal completion and handled errors clean them up; abrupt termination or filesystem recovery may leave data. File deletion is not secure erasure. Use a protected, locally encrypted temporary volume with free space for at least one compressed ZIP and a SQLite snapshot. Only ciphertext is written to the final encrypted backup destination.
- Symlinks, special files, incompatible filenames and case collisions are rejected. Old LibreGED versions and separate profiles are not covered by the same lock.
- `.lgbak` is a LibreGED-specific envelope; retain the recovery software and format documentation. AES-GCM is provided by an established cryptography library, but the application format has not undergone independent security review.
- Native Windows/macOS tests and large NAS tests remain open. Maintain multiple backups on separate media and verify recovery regularly.

## Guided recovery and reversible activation (alpha6)

Open **Backup and restore → Restore my documents**:

1. Select a dated history entry, or **Other file…** to import a ZIP/LGBAK archive (4 GiB browser upload limit). LGBAK archives prompt for the archive password. **Advanced options** allow a server-side path or verification without restoring.
2. Select **Restore my library** to activate the recovered copy or **Create a separate copy** to keep the current library active. Switching requires the installed launcher without an explicit `--root`; network mode must have been configured through the setup wizard. Legacy server launches offer only a separate copy.
3. Review the summary and confirm. Integrity is checked automatically during recovery. LibreGED creates a unique folder next to the launch profile (or server data in legacy mode) by default. **Choose a different location** accepts a new absolute path with an existing parent. Existing folders are never overwritten.

Use a sufficiently large local disk: the recovered folder contains both `Documents` and `data` (SQLite must not be stored on an SMB/NFS share). For large NAS libraries, select an appropriate volume and do not use this alpha with production. Switching is logical, not an overwrite of the original folders.

Close open Companion documents and stop direct NAS writes before confirming. After preparing the restored copy, LibreGED temporarily rejects new requests, drains existing ones, and creates and verifies a safety archive in the current backup directory. It uses the current encryption preference; if encrypted backups are locked, enter the current protection password directly in step 2. It may differ from the password of the archive being restored. There is no silent fallback to plaintext. The safety archive is excluded from automatic rotation. Allow space for the restored copy, safety archive and temporary files.

The candidate is initialized before atomically publishing `active-library.json` in the original **launch profile**. The HTTP(S) listener keeps its address and port; sessions, CSRF tokens and Companion tickets are not reused. Secondary accounts and permissions are restored; the current admin credential and HTTPS/network configuration are retained. The initiating browser reloads; network clients sign in again. Restored backup settings are retained with scheduling disabled. Review the destination and encryption preference before re-enabling scheduling.

On subsequent launches, use the same launcher and original `--data`, without `--root`. Do not move the launch profile or recovered folder. Older versions ignore the selector, so do not downgrade without checking which library will open. The selector is excluded from document archives. A safety-backup, initialization or selector-publication failure before commit leaves the previous library active. A recovered copy may remain; choose a fresh folder to retry.

The first recovery step offers the last safety archive, when available, for another recovery. If the engine cannot start after switching, stop it, open `RECUPERATION.sh`, `RECUPERATION.command` or `RECUPERATION.bat`, choose the original launch profile and select **Reactivate previous profile**. The previous database is checked and the selector is changed without deleting files. The next launch restores the previous accounts, passwords and settings. This requires a readable selector and available previous profile. Installed desktop shortcuts remain planned.

Native Windows/macOS tests, physical replacement preserving the exact NAS path, and independent document/data destination selection remain open. Do not use this alpha with a production library.
