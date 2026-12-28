"""Запуск Ansible с control plane по внутренним адресам обеих ВМ."""
import ipaddress
import json
import os
import shlex
import sys
from pathlib import Path
from urllib.request import urlopen

from artifacts import export
from lab import ROOT, RUN, app_revision, key, run, write_json
from verify import verify


def private_hosts(spec, private):
    network = ipaddress.ip_network(spec["subnet"])
    options = shlex.join([
        "-o", f"UserKnownHostsFile={private / 'known_hosts'}",
        "-o", "GlobalKnownHostsFile=/dev/null",
        "-o", "ServerAliveInterval=10",
        "-o", "ServerAliveCountMax=6",
    ])
    hosts = {}
    for name, node in spec["nodes"].items():
        ip = str(network[node["host"]])
        hosts[name] = {
            "ansible_host": ip,
            "ansible_port": 22,
            "ansible_user": "labops",
            "node_ip": ip,
            "ansible_ssh_private_key_file": str(private / "operator"),
            "ansible_ssh_common_args": options,
        }
    return hosts


def main():
    version, key_dir = sys.argv[1:]
    if version not in ("v1", "v2"):
        sys.exit("Укажите v1 или v2")
    folder = RUN / f"cloud-{version}"
    folder.mkdir(parents=True, exist_ok=True)
    spec = json.loads((ROOT / "versions" / f"{version}.json").read_text())
    hosts = private_hosts(spec, Path(key_dir).resolve())
    keys = {user["name"]: key(folder / user["name"]) for user in spec["users"]}
    groups = {
        "control_plane": {"hosts": {"cp": hosts["cp"]}},
        "workers": {"hosts": {"worker": hosts["worker"]}},
    }
    inputs = dict(spec, revision=app_revision(), target="cloud", user_keys=keys, artifacts=str(folder))
    write_json(folder / "inventory.yml", {"all": {"children": groups}})
    write_json(folder / "inputs.json", inputs)

    os.environ.update(ANSIBLE_CONFIG=str(ROOT / "ansible/ansible.cfg"), ANSIBLE_NOCOLOR="1", PYTHONUNBUFFERED="1")
    args = ["-i", folder / "inventory.yml"]
    run("ansible", *args, "all", "-m", "ping")
    run("ansible-playbook", *args, "ansible/site.yml", "-e", "@" + str(folder / "inputs.json"))
    verify(hosts, folder, spec, "cloud")
    export(hosts, folder, spec)

    evidence = ROOT / "evidence" / f"cloud-{version}"
    evidence.mkdir(parents=True, exist_ok=True)
    address = f"http://{hosts['worker']['node_ip']}:30081"
    for path, filename in [("/", "application.html"), ("/api/health", "application-response.json")]:
        with urlopen(address + path, timeout=10) as response:
            if response.status != 200:
                raise RuntimeError(f"NodePort {path} вернул HTTP {response.status}")
            (evidence / filename).write_bytes(response.read())


if __name__ == "__main__":
    main()
