# LibreGED NG Server — alpha3

> 1.0.0 : consulter README.md et RELEASE_CHECKLIST.md pour les limites et validations actuelles. / See README_EN.md and RELEASE_CHECKLIST.md for current limitations and validation. Historical sections are retained.

Use a new test library and a dedicated unprivileged account. Keep SQLite and profile data on a local disk; documents may reside on a system-mounted NAS. Keep TLS keys outside the library. Obtain a trusted certificate with a SAN matching the private network hostname/IP; no automatic certificate issuance or renewal is included.

Linux: install the DEB, then run `libreged-server interactive --lang en` as the service account. A desktop is not required. `libreged-server gui --lang en` is optional. Verify with `libreged-server check --data /PATH/Data`. For automated provisioning use `prepare --data /PATH/Data --root /PATH/Documents --hostname ged.example.test --port 8772 --cert /PATH/cert.pem --key /PATH/key.pem --password-stdin`, reading the password from a secure secret source through stdin. Existing profiles are not overwritten.

Generate the unit with `libreged-server systemd --data /PATH/Data --user SERVICEUSER` (optionally `--mount-point /mnt/nas`), redirect to a new unit file, inspect it and run `systemd-analyze verify`. Install the reviewed unit as root in `/etc/systemd/system/libreged-ng-test.service`, then `sudo systemctl daemon-reload` and `sudo systemctl start libreged-ng-test.service`. Verify trusted HTTPS from a client before enabling it. Use `systemctl status/stop/restart` and `journalctl -u libreged-ng-test.service`. Stop and disable before removing the unit; preserve the data directory. See SERVER.md for full commands.

Windows: use the console executable `LibreGED-NG.exe --server-config interactive --lang en` from PowerShell, then `--server-config check --data C:\PATH\Data` and `--server-service --data C:\PATH\Data` for foreground operation. A native SCM service candidate is provided in alpha3; see the dedicated section below. Use UNC paths for NAS access and verify account permissions.

macOS: use `/Applications/LibreGED\ NG.app/Contents/MacOS/LibreGED-NG --server-config interactive --lang en`. Export a candidate LaunchDaemon with `--server-config launchd --data /PATH/Data --user SERVICEUSER`. Review before installing as root:wheel (0644) in `/Library/LaunchDaemons`. Native launchd operation passed CI; physical testing remains outstanding. No GUI is required for the CLI. Keep the executable in an administrator-managed location.

All platforms: verify client certificate trust, restrict firewall access to your private network, and do not expose the server directly to the Internet. Encrypted scheduled backup unlocking after restart is not yet automated.

## Alpha3: native Windows SCM service (candidate)

Use the complete trusted frozen `dist/LibreGED-NG` bundle in an administrator-managed `Program Files\LibreGED NG Server` directory, with inherited Program Files ACLs. Never register the per-user Desktop or portable executable. A separate Server installer is not yet provided; extract the CI artifact `*-windows-x64-server.zip` into this protected directory or copy the complete locally built bundle. Create a fresh local test profile under a restricted ProgramData directory, with TLS keys outside Documents. Grant only SYSTEM, administrators and the intended service account access. The default service account is `NT AUTHORITY\LocalService`; grant read/execute on the program, read on TLS material and modify on profile and test documents. For authenticated SMB use a dedicated non-administrative service account with UNC access, configured in Windows Services without putting its password on the command line.

In elevated PowerShell:

```powershell
$exe = Join-Path $env:ProgramFiles 'LibreGED NG Server\LibreGED-NG.exe'
$data = Join-Path $env:ProgramData 'LibreGED-NG-Server-Test\Data'
& $exe --server-config interactive --lang en
# Enter the above data path and the test library settings.
& $exe --server-config check --data $data
& $exe --windows-service-admin install --data $data
& $exe --windows-service-admin start
& $exe --windows-service-admin status
```

The fixed service name is `LibreGEDNGServer`; installation is manual-start only and refuses an existing service. Check trusted HTTPS and the profile logs before enabling boot startup with `--windows-service-admin enable`. Commands `restart`, `disable`, `stop` and `remove` manage the service; stop before removal. Data are retained. The SCM Running status does not establish application readiness. `--server-service --data ...` remains the foreground option; `--windows-service` is SCM-only. No firewall rules, certificates or backup secrets are created automatically.

## Alpha3: macOS LaunchDaemon lifecycle

Use the non-portable app in administrator-managed `/Applications`, with a dedicated non-root service account. Export a plist with `--server-config launchd --data /PATH/Data --user SERVICEUSER`, inspect it and run `plutil -lint`. Refuse an existing service or plist; install the reviewed file as root:wheel mode 0644 in `/Library/LaunchDaemons/org.technifree.libreged-ng.server.plist`. Use `sudo launchctl bootstrap system /Library/LaunchDaemons/org.technifree.libreged-ng.server.plist`, `sudo launchctl print system/org.technifree.libreged-ng.server`, and `sudo launchctl bootout system/org.technifree.libreged-ng.server`. Wait for graceful shutdown before reloading or deleting only the test plist. Do not use `kickstart -k` for graceful restart. NAS mounts must be system-level and accessible to the service account; mount guarding remains Linux-only. Native CI lifecycle checks are added for Windows and both macOS architectures; physical validation is still required.


## Runtime NAS protection (alpha4)

On Linux, set `--mount-point` when generating the systemd unit (or `--server-mount` for direct startup). The guard checks mount and library identity before API operations, during indexing and before publishing backups. A detected loss or replacement latches the failure until the mount is verified and the service restarted. Document API calls return HTTP 503; incomplete scans preserve missing index entries. Online activation of restored libraries is disabled for guarded profiles; restore separately and migrate offline. This is an on-demand guard, not a continuous watchdog: blocked network filesystem calls can still hang and outages between checks may escape detection. Windows/macOS mount guards, real NAS testing, unattended encrypted backups and certificate issuance remain outstanding.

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
