# LibreGED NG Server — alpha2

Use a new test library and a dedicated unprivileged account. Keep SQLite and profile data on a local disk; documents may reside on a system-mounted NAS. Keep TLS keys outside the library. Obtain a trusted certificate with a SAN matching the private network hostname/IP; no automatic certificate issuance or renewal is included.

Linux: install the DEB, then run `libreged-server interactive --lang en` as the service account. A desktop is not required. `libreged-server gui --lang en` is optional. Verify with `libreged-server check --data /PATH/Data`. For automated provisioning use `prepare --data /PATH/Data --root /PATH/Documents --hostname ged.example.test --port 8772 --cert /PATH/cert.pem --key /PATH/key.pem --password-stdin`, reading the password from a secure secret source through stdin. Existing profiles are not overwritten.

Generate the unit with `libreged-server systemd --data /PATH/Data --user SERVICEUSER` (optionally `--mount-point /mnt/nas`), redirect to a new unit file, inspect it and run `systemd-analyze verify`. Install the reviewed unit as root in `/etc/systemd/system/libreged-ng-test.service`, then `sudo systemctl daemon-reload` and `sudo systemctl start libreged-ng-test.service`. Verify trusted HTTPS from a client before enabling it. Use `systemctl status/stop/restart` and `journalctl -u libreged-ng-test.service`. Stop and disable before removing the unit; preserve the data directory. See SERVER.md for full commands.

Windows: use the console executable `LibreGED-NG.exe --server-config interactive --lang en` from PowerShell, then `--server-config check --data C:\PATH\Data` and `--server-service --data C:\PATH\Data` for foreground operation. A native SCM service is not yet provided. Use UNC paths for NAS access and verify account permissions.

macOS: use `/Applications/LibreGED\ NG.app/Contents/MacOS/LibreGED-NG --server-config interactive --lang en`. Export a candidate LaunchDaemon with `--server-config launchd --data /PATH/Data --user SERVICEUSER`. Review before installing as root:wheel (0644) in `/Library/LaunchDaemons`. Native launchd operation is not yet validated. No GUI is required for the CLI. Keep the executable in an administrator-managed location.

All platforms: verify client certificate trust, restrict firewall access to your private network, and do not expose the server directly to the Internet. Encrypted scheduled backup unlocking after restart is not yet automated.
