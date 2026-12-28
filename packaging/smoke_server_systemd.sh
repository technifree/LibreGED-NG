#!/bin/bash
# Dedicated GitHub-hosted Linux runner only. Never run on a production server.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_OS:-} == Linux ]] || { echo 'Dedicated Linux CI runner required'; exit 1; }
unit=libreged-ng-ci-test.service
unitfile=/etc/systemd/system/$unit
[[ ! -e "$unitfile" ]] || { echo 'Existing test unit; refusing'; exit 1; }
base=$(mktemp -d "$HOME/libreged-server-ci-XXXXXXXX")
installed=0
cleanup() {
  if [[ $installed == 1 ]]; then
    sudo systemctl stop "$unit" || true
    sudo journalctl -u "$unit" -n 60 --no-pager || true
    sudo rm -f "$unitfile"
    sudo systemctl daemon-reload || true
  fi
  rm -rf -- "$base"
}
trap cleanup EXIT
mkdir "$base/Documents"
printf 'server test\n' > "$base/Documents/document.txt"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=ged.example.test' -addext 'subjectAltName=DNS:ged.example.test' -keyout "$base/key.pem" -out "$base/cert.pem" 2>/dev/null
chmod 600 "$base/key.pem"
port=$(python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
# Test-only generated credential, not a production password.
printf '%s\n' 'ci-only-test-password-123' | libreged-server prepare --data "$base/Data" --root "$base/Documents" --hostname ged.example.test --port "$port" --cert "$base/cert.pem" --key "$base/key.pem" --password-stdin
libreged-server check --data "$base/Data"
libreged-server systemd --data "$base/Data" --user "$(id -un)" > "$base/$unit"
systemd-analyze verify "$base/$unit"
sudo install -m 0644 "$base/$unit" "$unitfile"
installed=1
sudo systemctl daemon-reload
health() {
  for i in $(seq 1 60); do
    if curl --silent --fail --max-time 2 --noproxy '*' --cacert "$base/cert.pem" --resolve "ged.example.test:$port:127.0.0.1" "https://ged.example.test:$port/api/native/health" > "$base/health.json"; then
      python -c 'import json,sys; assert json.load(open(sys.argv[1]))["app"]=="LibreGED NG"' "$base/health.json"
      return 0
    fi
    sleep 1
  done
  return 1
}
sudo systemctl start "$unit"
health
sudo systemctl restart "$unit"
health
sudo systemctl stop "$unit"
flock -n "$base/Data/.instance.lock" -c true
test -f "$base/Data/ged.sqlite3"
grep -qx 'server test' "$base/Documents/document.txt"
echo 'PASS: installed DEB, systemd HTTPS start, restart, stop, lock and documents'
