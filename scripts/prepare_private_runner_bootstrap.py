"""Подготовка cloud-init для запуска Ansible из сети v2."""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml


def github_host_key():
    path = Path.home() / ".ssh/known_hosts"
    try:
        records = subprocess.check_output(["ssh-keygen", "-F", "github.com", "-f", str(path)], text=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Проверьте ключ github.com в {path}") from error

    # Поиск ssh-keygen работает и с хешированными именами хостов.
    keys = set()
    for line in records.splitlines():
        parts = line.split()
        if not parts or line.startswith("#"):
            continue
        if parts[0] == "@revoked":
            raise SystemExit(f"В {path} отмечен отозванный ключ github.com")
        if len(parts) >= 3 and parts[1] == "ssh-ed25519" and re.fullmatch(r"[A-Za-z0-9+/]{68}", parts[2]):
            keys.add(parts[2])
    if len(keys) != 1:
        raise SystemExit(f"Проверьте, что в {path} есть один доверенный ключ Ed25519 для github.com")
    return "[ssh.github.com]:443 ssh-ed25519 " + keys.pop()


if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", sys.argv[1]):
    raise SystemExit("Укажите репозиторий в формате OWNER/PRIVATE_LAB_REPO")

repo = sys.argv[1]
folder = Path.cwd() / ".run/cloud-v2"
operator = (folder / "operator.pub").read_text().strip()
pin = github_host_key()

common = '''#!/bin/bash
set -eu
umask 077
P=/var/lib/itmo-bootstrap
install -d -m700 "$P"
exec > >(tee -a "$P/bootstrap.log" /dev/ttyS0) 2>&1
getmeta() {
  python3 - "$1" <<'PY'
import sys
import urllib.request

base = "http://169.254.169.254/computeMetadata/v1/instance/attributes/"
request = urllib.request.Request(base + sys.argv[1], headers={"Metadata-Flavor": "Google"})
with urllib.request.urlopen(request, timeout=4) as response:
    sys.stdout.buffer.write(response.read())
PY
}

waitmeta() {
  for i in $(seq 1 100); do
    if getmeta "$1" > "$2.tmp" 2>/dev/null && test -s "$2.tmp"; then
      mv "$2.tmp" "$2"
      echo "ITMO_METADATA_READY $1"
      return 0
    fi
    if (( i % 6 == 0 )); then echo "ITMO_WAIT_METADATA $1 ($i)"; fi
    sleep 5
  done
  return 1
}

cloud-init status --wait >/dev/null
echo "ITMO_HOST $(cat /etc/ssh/ssh_host_ed25519_key.pub)"
'''

worker = common + '''
waitmeta itmo-operator-pub "$P/operator.pub"
grep -Eq '^ssh-ed25519 [A-Za-z0-9+/]{68}( |$)' "$P/operator.pub"
install -d -m700 -o labops -g labops /home/labops/.ssh
grep -Fxq "$(cat "$P/operator.pub")" /home/labops/.ssh/authorized_keys || cat "$P/operator.pub" >> /home/labops/.ssh/authorized_keys
chown labops:labops /home/labops/.ssh/authorized_keys
chmod 600 /home/labops/.ssh/authorized_keys
touch "$P/ready"
echo ITMO_WORKER_READY
'''

cp = common + r'''
test -e "$P/operator" || ssh-keygen -q -t ed25519 -N "" -f "$P/operator" -C itmo-v2-operator
test -e "$P/repo" || ssh-keygen -q -t ed25519 -N "" -f "$P/repo" -C itmo-v2-repo
echo "ITMO_OPERATOR $(cat "$P/operator.pub")"
echo "ITMO_REPO $(cat "$P/repo.pub")"
install -d -m700 -o labops -g labops /home/labops/.ssh
grep -Fxq "$(cat "$P/operator.pub")" /home/labops/.ssh/authorized_keys || cat "$P/operator.pub" >> /home/labops/.ssh/authorized_keys
chown labops:labops /home/labops/.ssh/authorized_keys; chmod 600 /home/labops/.ssh/authorized_keys
waitmeta itmo-known-hosts "$P/known_hosts"
grep -Eq '^10\.82\.0\.10 ssh-ed25519 ' "$P/known_hosts"
grep -Eq '^10\.82\.0\.11 ssh-ed25519 ' "$P/known_hosts"
if [ ! -e "$P/upgrade-complete" ]; then
 export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
 apt-get update -qq
 apt-get -y dist-upgrade
 apt-get install -y python3-venv git openssh-client curl
 touch "$P/upgrade-complete"
 if [ -e /var/run/reboot-required ]; then systemctl reboot; exit 0; fi
fi
'''
cp += f'''printf '%s\\n' '{pin}' > "$P/github-hosts"
'''
cp += r'''
export GIT_SSH_COMMAND="ssh -F /dev/null -i $P/repo -o IdentitiesOnly=yes -o BatchMode=yes \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$P/github-hosts -o GlobalKnownHostsFile=/dev/null -o ConnectTimeout=15"
URL=ssh://git@ssh.github.com:443/PRIVATE_REPO_PLACEHOLDER.git
for i in $(seq 1 24); do
 if git ls-remote "$URL" refs/heads/main >/dev/null; then break; fi
 sleep 5
done
test -d "$P/project/.git" || git clone --branch main "$URL" "$P/project"
echo ITMO_REPOSITORY_CLONED
cd "$P/project"
python3 -m venv .venv
.venv/bin/pip -q install -r requirements.txt
export PATH="$PWD/.venv/bin:$PATH" PYTHONUNBUFFERED=1
for i in $(seq 1 60); do
 if ssh -F /dev/null -i "$P/operator" -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile="$P/known_hosts" -o GlobalKnownHostsFile=/dev/null \
    -o BatchMode=yes -o ConnectTimeout=4 labops@10.202.0.11 \
    'sudo test -f /var/lib/itmo-bootstrap/ready && cloud-init status --wait >/dev/null'; then break; fi
 if [ "$i" -eq 60 ]; then
   echo 'Worker не ответил. Проверьте cloud-init и SSH.' >&2
   exit 1
 fi
 sleep 5
done
mkdir -p evidence/cloud-v2
set +e
python scripts/cloud_runner.py v2 "$P" 2>&1 | tee evidence/cloud-v2/private-run.txt
rc=${PIPESTATUS[0]}
set -e
test "$rc" -eq 0
grep -q 'PASS  cloud / v2' evidence/cloud-v2/private-run.txt
cp .run/cloud-v2/export/* evidence/cloud-v2/
if grep -Eq 'BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY|kubeadm join .*--token [a-z0-9]{6}\.[a-z0-9]{16}' evidence/cloud-v2/private-run.txt; then
  echo 'В журнале возможен секрет. Экспорт остановлен.' >&2
  exit 1
fi
git checkout -b cloud-v2-run
git config user.name 'ITMO lab'
git config user.email 'itmo-lab@users.noreply.github.com'
git add evidence/cloud-v2
git add -f .run/cloud-v2/iac-demo-v2-*.tar
git commit -m 'Verified v2 cloud deployment and Linux amd64 image'
git push origin HEAD:refs/heads/cloud-v2-run
touch "$P/complete"
echo ITMO_CLOUD_V2_DONE
'''
cp = cp.replace("PRIVATE_REPO_PLACEHOLDER", repo)

unit = '''[Unit]
Description=ITMO isolated lab bootstrap
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
ExecStart=/usr/local/sbin/itmo-bootstrap
TimeoutStartSec=1800
RemainAfterExit=yes
'''

timer = '''[Unit]
Description=Start ITMO isolated lab after boot
[Timer]
OnBootSec=35s
Unit=itmo-bootstrap.service
[Install]
WantedBy=timers.target
'''


def cloud_config(script):
    files = [
        ("/usr/local/sbin/itmo-bootstrap", "0700", script),
        ("/etc/systemd/system/itmo-bootstrap.service", "0644", unit),
        ("/etc/systemd/system/itmo-bootstrap.timer", "0644", timer),
    ]
    config = {
        "ssh_pwauth": False,
        "users": [{
            "name": "labops",
            "shell": "/bin/bash",
            "sudo": ["ALL=(ALL) NOPASSWD:ALL"],
            "lock_passwd": True,
            "ssh_authorized_keys": [operator],
        }],
        "write_files": [
            {"path": path, "owner": "root:root", "permissions": mode, "content": text}
            for path, mode, text in files
        ],
        "runcmd": [
            ["systemctl", "daemon-reload"],
            ["systemctl", "enable", "--now", "itmo-bootstrap.timer"],
        ],
    }
    return "#cloud-config\n" + yaml.safe_dump(config, sort_keys=False)


def update_tfvars(text, config):
    lines = ["bootstrap_user_data = {"]
    for name, value in config.items():
        # Terraform не должен интерполировать переменные Bash.
        escaped = json.dumps(value, ensure_ascii=False).replace("${", "$${").replace("%{", "%%{")
        lines.append(f"  {name} = {escaped}")
    block = "\n".join(lines + ["}"])

    if not re.search(r"(?m)^\s*bootstrap_user_data\s*=", text):
        return text.rstrip() + "\n" + block + "\n"

    # Заменяем только четыре строки, которые записал генератор.
    pattern = r'(?m)^bootstrap_user_data = \{\n  cp = "[^\n]*"\n  worker = "[^\n]*"\n\}$'
    updated, count = re.subn(pattern, lambda _: block, text)
    if count != 1 or len(re.findall(r"(?m)^\s*bootstrap_user_data\s*=", text)) != 1:
        raise SystemExit("Проверьте блок bootstrap_user_data в operator.tfvars. Файл оставлен без изменений.")
    return updated


config = {"cp": cloud_config(cp), "worker": cloud_config(worker)}
tfvars = folder / "operator.tfvars"
updated = update_tfvars(tfvars.read_text(), config)
(folder / "boot-source.json").write_text(json.dumps(config))
tfvars.write_text(updated)
