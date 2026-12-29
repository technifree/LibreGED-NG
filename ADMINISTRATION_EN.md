# LibreGED NG 1.0.1 — Administration

[Français](ADMINISTRATION.md) · [Home](README_EN.md) · [Installation](INSTALLATION_EN.md) · [User guide](USER_GUIDE.md)

## 1. Choose a deployment

Standalone mode is sufficient for a single computer. For multiple users, run one LibreGED engine on an available computer or server and provide each user with an HTTPS address and individual account. A NAS can store documents without running LibreGED itself. Keep SQLite and the profile on a local disk, never SMB/NFS. A NAS without a compatible environment cannot run the DEB directly.

```text
Clients / phones / tablets
          | HTTPS (private LAN)
     LibreGED NG server
       |             |
 Profile + SQLite   Documents
 (local disk)       (local or NAS)
```

The following procedures are for server administrators. Start with a separate test profile and test documents, not an existing installation.

## 2. Prepare secure network access

- Choose a non-privileged OS account, local data directory, document directory and separate backup destination. Check service-account permissions.
- Configure a DNS name resolved by clients and a valid PEM certificate for that name, with the necessary chain and matching private key. Protect the key outside Documents. LibreGED does not issue or renew certificates automatically.
- Prefer a certificate trusted by all clients; private authorities require client trust configuration. Browser exceptions do not suffice for Companion.
- Restrict the configured firewall port to the trusted LAN. Do not forward it to the Internet. Managed network mode requires HTTPS.

## 3. Linux server (DEB and systemd)

Install the DEB using the [installation guide](INSTALLATION_EN.md). Sign in as the non-root account that will run LibreGED. Prepare a writable test document directory. Adapt the example paths below.

```sh
DATA="$HOME/LibreGED-Server-Test/Data"
libreged-server interactive --lang en
# Enter the above DATA path, documents, hostname, port,
# certificate and key in the assistant.
libreged-server check --data "$DATA"
```

On a desktop, `libreged-server gui --lang en` also creates a fresh profile. Choose an admin password of at least 12 characters. Never put secrets in command arguments.

Generate a systemd unit without installing it yet:

```sh
UNIT="$HOME/libreged-ng-test.service"
libreged-server systemd --data "$DATA" --user "$(id -un)" > "$UNIT"
cat "$UNIT"
sudo systemd-analyze verify "$UNIT"
```

For a NAS mounted on the server, add `--mount-point /mnt/nas-ged` to the generation command, replacing the example with the real mount point. Configure a persistent system-level mount. Check User, ExecStart and permissions. Startup must refuse a missing required mount. Do not overwrite an existing unit.

After review, only if the unit name is unused:

```sh
sudo install -m 0644 "$UNIT" /etc/systemd/system/libreged-ng-test.service
sudo systemctl daemon-reload
sudo systemctl start libreged-ng-test.service
sudo systemctl status libreged-ng-test.service --no-pager
sudo journalctl -u libreged-ng-test.service -n 40 --no-pager
```

From another LAN client, open `https://YOUR-HOST:PORT/` using the configured port, verify TLS trust, sign in as `admin` and test the library. Only then enable boot startup:

```sh
sudo systemctl enable libreged-ng-test.service
```

Routine commands: `sudo systemctl stop libreged-ng-test.service`, `sudo systemctl restart libreged-ng-test.service`, `sudo systemctl disable --now libreged-ng-test.service`. Use the actual unit name if different. Installing the DEB alone does not create or enable a service.

## 4. Windows server (Server ZIP)

Advanced procedure requiring target-machine testing on compatible x64 Windows. Use the separate Server ZIP, not the Desktop installer. Install the [Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/) if needed.

Extract the complete bundle to `C:\Program Files\LibreGED NG Server`, without a portable marker. Restrict program modifications to SYSTEM and administrators. Prepare `C:\ProgramData\LibreGED-NG-Server-Test` with restrictive ACLs, Documents and TLS keys outside Documents. The default service account is `NT AUTHORITY\LocalService`; grant read/execute on the program, read on the TLS key, modify on data and documents. For authenticated SMB, configure an authorized non-admin service account in Windows Services and use a UNC path, not a mapped drive. Check permissions first.

In elevated PowerShell:

```powershell
$exe = Join-Path $env:ProgramFiles 'LibreGED NG Server\LibreGED-NG.exe'
$data = Join-Path $env:ProgramData 'LibreGED-NG-Server-Test\Data'
& $exe --server-config interactive --lang en
# Enter the above $data path and test settings in the assistant.
& $exe --server-config check --data $data
& $exe --windows-service-admin install --data $data
& $exe --windows-service-admin start
& $exe --windows-service-admin status
```

The fixed `LibreGEDNGServer` service is manual-start and refuses an existing service. Check the service account, logs and trusted HTTPS from a client. After validation, `& $exe --windows-service-admin enable` enables startup. Use `restart`, `stop`, `disable`, `remove` to manage the service; stop before removal. Data are retained. Do not register the foreground engine directly with sc.exe.

## 5. Intel macOS server (advanced)

The launchd lifecycle has CI coverage but physical testing is pending. Use the non-portable app in administrator-managed `/Applications`, a dedicated non-root service account and a separate test profile. Configure and check the profile:

```sh
EXE='/Applications/LibreGED NG.app/Contents/MacOS/LibreGED-NG'
"$EXE" --server-config interactive --lang en
"$EXE" --server-config check --data /PATH/TEST/Data
"$EXE" --server-config launchd --data /PATH/TEST/Data --user ACCOUNT > "$HOME/libreged-ng-test.plist"
plutil -lint "$HOME/libreged-ng-test.plist"
```

Replace paths and ACCOUNT with your values. Review ProgramArguments, UserName and Label. Do not overwrite an existing service or plist. After review:

```sh
sudo install -o root -g wheel -m 0644 "$HOME/libreged-ng-test.plist" /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist
sudo launchctl bootstrap system /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist
sudo launchctl print system/org.technifree.libreged-ng.server
```

Check HTTPS and logs. Stop with `sudo launchctl bootout system/org.technifree.libreged-ng.server`; wait for graceful shutdown before reloading or removing only the test plist. Do not force restart with `kickstart -k`. NAS mounts must be system-level; automatic mount guarding is Linux-only.

## 6. Accounts and access

Sign in as admin and open account/access management in the main menu. Create individual accounts, choose reader (viewing) or contributor (permitted actions), then assign folder access. Test each role using a secondary account before exposing real documents. Do not share the admin account. Use unique passwords. In a managed network profile the admin can change their password in My profile (current password required, minimum 12 characters); affected sessions are revoked. Disable unused accounts. SMTP is not required.

If the admin password is lost, use the local recovery procedure in the [network reference (French)](GUIDE_RESEAU.md), adapted to the profile and startup mode. Do not delete the database. The historical guide describes a source-based command, not a confirmed password-recovery shortcut for every binary.

## 7. Backups and restoration

As admin, open Backup and recovery. Select a destination separate from profile and documents, accessible to the server. In network mode the path is on the server, not on the client.

| Format | Protection |
|---|---|
| ZIP | Integrity checked, documents unencrypted |
| LGBAK | AES-256-GCM encrypted archive, separate passphrase, at least 12 characters |

Choose protection in backup settings, save and start a backup. Keep an independent copy, preferably off-server, and store the passphrase separately: it cannot be recovered. Set schedule, time and retention as needed; the engine must run at the scheduled time. Manually unlock encrypted scheduled backups after each restart; there is no silent plaintext fallback. Check archive integrity and dates.

To restore, select the restore action and an archive. Choose **Create an independent copy** for the first test. Use a new directory with adequate space and local SQLite storage. Check documents, tags, Trash and versions. Do not erase the original. Activation depends on profile type and is disabled for guarded NAS profiles. Restore separately and plan offline migration in that case. Close Companion and stop external writes before switching. Sessions are invalidated; review accounts, encryption and backup destination, and re-enable scheduling if appropriate.

If the engine cannot start, stop it fully and use the edition's recovery assistant (for example the Linux DEB or Windows Recovery shortcut). See [detailed backup reference](GUIDE_SAUVEGARDE_EN.md) for formats and limits; source-based commands are for development installations.

## 8. Operations and troubleshooting

- Missing NAS: stop operations, verify the mount and library, then restart the service. Never reindex an empty substitute. Linux guarding checks certain operations, not continuously; filesystem calls may still hang.
- Expired certificate: renew outside LibreGED, protect the key and restart the service. Check client trust.
- Connection failure: check service, DNS, port, firewall, certificate name and chain. Running service status does not prove HTTPS readiness.
- Upgrade: back up and test restoration, stop service and Companion, replace program files only, restart with the same profile and check access and logs.

Logs (`libreged.log` in data, systemd journal or Windows events) may contain private information. Redact before sharing. See [Security](SECURITY.md) and [server reference](SERVER_EN.md). CI is not an independent security audit.
