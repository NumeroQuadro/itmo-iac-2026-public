#!/usr/bin/env python3
"""Изолированный запуск проекта. Команды облака отделены от локального стенда."""
import hashlib
import ipaddress
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / ".run"
TOOLS = ROOT / ".tools"
LIMA = ROOT / ".l"


def run(*args, capture=False, **kwargs):
    # Иначе SSH может прочитать следующую команду из канала.
    kwargs.setdefault('stdin', subprocess.DEVNULL)
    return subprocess.run([str(x) for x in args], check=True, text=True,
                          stdout=subprocess.PIPE if capture else None, **kwargs).stdout


def clean_environment():
    os.chdir(ROOT)
    os.umask(0o077)
    for name in ("home", "tmp", "cache", "ansible", "cp"):
        (RUN / name).mkdir(parents=True, exist_ok=True)
    (TOOLS / "providers").mkdir(parents=True, exist_ok=True)
    path = [ROOT / ".venv/bin", TOOLS / "bin", TOOLS / "lima/bin"]
    os.environ.clear()
    os.environ.update({
        "HOME": str(RUN / "home"), "LIMA_HOME": str(LIMA),
        "TMPDIR": str(RUN / "tmp"), "XDG_CACHE_HOME": str(RUN / "cache"),
        "PATH": ":".join(map(str, path)) + ":/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "LANG": "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8",
        "CHECKPOINT_DISABLE": "1", "TF_IN_AUTOMATION": "1",
        "TF_PLUGIN_CACHE_DIR": str(TOOLS / "providers"),
        "ANSIBLE_CONFIG": str(ROOT / "ansible/ansible.cfg"),
        "ANSIBLE_LOCAL_TEMP": str(RUN / "ansible"),
        "ANSIBLE_SSH_CONTROL_PATH_DIR": str(RUN / "cp"),
        "ANSIBLE_NOCOLOR": "1", "PYTHONDONTWRITEBYTECODE": "1",
    })


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def key(path):
    if not path.exists():
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", path, "-C", "itmo-lab")
    return Path(str(path) + ".pub").read_text().strip()


def lima_list():
    lines = run("limactl", "list", "--json", capture=True).splitlines()
    return {vm["name"]: vm for vm in map(json.loads, lines)}


def get_host(target, folder, spec, node):
    vm_name = f"{spec['version']}-{node}"
    if target == "local":
        vm = lima_list().get(vm_name, {})
        if vm.get("status") != "Running" or vm.get("sshAddress") != "127.0.0.1":
            sys.exit(f"{vm_name} не запущена. Выполните make local-up V={spec['version']}")
        port = int(vm["sshLocalPort"])
        host = "127.0.0.1"
        private_key = LIMA / "_config/user"
        known = LIMA / vm_name / "ssh.known_hosts"
        options = ["-o", "HostKeyAlias=lima-" + vm_name]
        node_ip = run("ssh", "-nF", LIMA / vm_name / "ssh.config", "lima-" + vm_name,
                      "ip -4 -o addr show dev eth0 scope global | awk 'NR==1 {print $4}'",
                      capture=True).strip().split("/")[0]
    else:
        data = json.loads((folder / "machines.json").read_text())[node]
        host, port, node_ip = data["ansible_host"], 22, data["node_ip"]
        if data["name"] != "itmo-" + vm_name or not ipaddress.IPv4Address(host).is_global:
            sys.exit("Неожиданная ВМ в выводе Terraform")
        private_key, known, options = folder / "operator", folder / "known_hosts", []
        proxy = folder / ("ssh-proxy-command-" + node)
        if not proxy.is_file():
            proxy = folder / "ssh-proxy-command"
        if proxy.is_file():
            command = proxy.read_text().strip()
            if not command or "\n" in command:
                sys.exit("Некорректная локальная команда SSH ProxyCommand")
            options.extend(["-o", "ProxyCommand=" + command])
        options.extend(["-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=6"])
    options.extend(["-o", f"UserKnownHostsFile={known}", "-o", "GlobalKnownHostsFile=/dev/null"])
    if not known.is_file():
        sys.exit(f"Сначала подтвердите SSH-ключи узлов в {known}")
    return {"ansible_host": host, "ansible_port": port, "ansible_user": "labops",
            "node_ip": str(ipaddress.IPv4Address(node_ip)),
            "ansible_ssh_private_key_file": str(private_key), "ansible_ssh_common_args": shlex.join(options)}


def inventory(target, folder, spec):
    hosts = {n: get_host(target, folder, spec, n) for n in ("cp", "worker")}
    if hosts["cp"]["node_ip"] == hosts["worker"]["node_ip"]:
        sys.exit("Узлы должны быть разными")
    inv = {"all": {"children": {
        "control_plane": {"hosts": {"cp": hosts["cp"]}},
        "workers": {"hosts": {"worker": hosts["worker"]}},
    }}}
    write_json(folder / "inventory.yml", inv)
    return hosts


def app_revision():
    digest = hashlib.sha256()
    for name in (".dockerignore", "Dockerfile", "index.html", "server.py"):
        digest.update(name.encode() + b"\0" + (ROOT / "app" / name).read_bytes() + b"\0")
    return digest.hexdigest()[:12]


def deploy(target, folder, spec, tags):
    inventory(target, folder, spec)
    keys = {a["name"]: key(folder / a["name"]) for a in spec["users"]}
    write_json(folder / "inputs.json", dict(spec, revision=app_revision(), target=target, user_keys=keys, artifacts=str(folder)))
    args = ["-i", folder / "inventory.yml"]
    run("ansible", *args, "all", "-m", "ping")
    run("ansible-playbook", *args, "ansible/site.yml", "-e", "@" + str(folder / "inputs.json"),
        *(["--tags", tags] if tags else []))


def ssh(host, folder, user):
    identity = host["ansible_ssh_private_key_file"] if user == "labops" else folder / user
    return ["ssh", "-F", "/dev/null", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=yes", "-o", "ForwardAgent=no", "-o", "ConnectTimeout=12",
            *shlex.split(host["ansible_ssh_common_args"]), "-i", identity,
            "-p", str(host["ansible_port"]), user + "@" + host["ansible_host"]]


def main():
    action, target, version, *extra = sys.argv[1:]
    if target not in ("local", "cloud") or version not in ("v1", "v2"):
        sys.exit("MODE=local|cloud V=v1|v2")
    if action.startswith("local-"):
        target = "local"
    if action.startswith("cloud-"):
        target = "cloud"
    if target == "cloud" and action in ("cloud-apply", "cloud-destroy", "deploy"):
        expected = f"{action}-{version}"
        if os.environ.get("CONFIRM") != expected:
            print(f"Операция с облаком заблокирована. Сначала проверьте план. Подтверждение CONFIRM={expected}.", file=sys.stderr)
            sys.exit(3)
    clean_environment()
    folder = RUN / f"{target}-{version}"
    folder.mkdir(exist_ok=True)
    spec = json.loads((ROOT / f"versions/{version}.json").read_text())
    if spec["version"] != version:
        sys.exit("Версия в JSON не совпадает с именем файла")
    if action.startswith(("local-", "cloud-")):
        import infrastructure
        if action == "local-up":
            infrastructure.local_up(folder, spec)
        elif action == "local-stop":
            infrastructure.local_stop(version)
        elif target == "cloud":
            infrastructure.cloud(action, folder, spec)
        else:
            sys.exit("Неизвестная команда")
    elif action == "deploy":
        deploy(target, folder, spec, extra[0] if extra else "")
    elif action in ("verify", "tunnel", "login", "artifacts"):
        hosts = inventory(target, folder, spec)
        if action == "verify":
            from verify import verify
            verify(hosts, folder, spec, target)
        elif action == "artifacts":
            from artifacts import export
            export(hosts, folder, spec)
        elif action == "tunnel":
            from tunnel import tunnel
            if not extra[0].isdigit():
                sys.exit("PORT должен быть числом")
            tunnel(hosts, folder, version, int(extra[0]))
        else:
            node, user = extra
            if node not in hosts or user not in {a["name"] for a in spec["users"]}:
                sys.exit("Проверьте NODE и AS")
            os.execvp("ssh", ssh(hosts[node], folder, user))
    else:
        sys.exit("Неизвестная команда")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except FileNotFoundError as exc:
        sys.exit(f"Не найдено {exc.filename}. См. make setup и README.")
    except KeyboardInterrupt:
        sys.exit(130)
