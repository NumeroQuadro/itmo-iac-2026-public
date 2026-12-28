import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import yaml

from lab import LIMA, ROOT, RUN, TOOLS, inventory, key, lima_list, run, write_json


def terraform(mode, *args, capture=False):
    return run("terraform", "-chdir=infra/" + mode, *args, capture=capture)


def init(mode, folder):
    os.environ["TF_DATA_DIR"] = str(folder / "tf")
    terraform(mode, "init", "-input=false", "-no-color", "-reconfigure",
              "-backend-config=path=" + str(folder / "terraform.tfstate"))


def local_up(folder, spec):
    if sys.platform != "darwin" or os.uname().machine != "arm64":
        sys.exit("Стенд Lima рассчитан на Mac с Apple Silicon.")
    version = spec["version"]
    config = yaml.safe_load((ROOT / "infra/local/lima.yaml").read_text())
    image = TOOLS / "noble.img"
    if image.exists():
        with image.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if "sha256:" + digest != config["images"][0]["digest"]:
            sys.exit("Не совпала контрольная сумма Ubuntu. Повторите make setup.")
        config["images"][0]["location"] = str(image)
    (RUN / "lima.yaml").write_text(yaml.safe_dump(config, sort_keys=False))
    run("limactl", "validate", RUN / "lima.yaml")
    init("local", folder)
    plan = str(folder / "lab.tfplan")
    terraform("local", "plan", "-input=false", "-no-color", "-var=release=" + version, "-out=" + plan)
    # terraform_data не замечает остановку ВМ в Lima.
    terraform("local", "apply", "-no-color", "-parallelism=1", plan)
    actual = lima_list()
    machines = json.loads(terraform("local", "output", "-json", "machines", capture=True))
    for node, machine in machines.items():
        name = machine["name"]
        vm = actual.get(name)
        if not vm:
            sys.exit(f"{name} отсутствует. Проверьте локальное состояние Terraform и каталог .l.")
        if (vm["cpus"], vm["memory"]) != (machine["cores"], machine["memory"] * 2**30):
            sys.exit(f"Размер {name} не совпадает с конфигурацией. Используйте отдельную версию.")
        if vm["status"] != "Running":
            run("limactl", "start", "-y", "--timeout", "8m", name)
    hosts = inventory("local", folder, spec)
    for name, host in hosts.items():
        print(f"{name}: {host['node_ip']} (SSH 127.0.0.1:{host['ansible_port']})")


def local_stop(version):
    actual = lima_list()
    for node in ("worker", "cp"):
        name = f"{version}-{node}"
        if actual.get(name, {}).get("status") == "Running":
            run("limactl", "stop", name)


def cloud(action, folder, spec):
    version = spec["version"]
    config = folder / "operator.tfvars"
    if action == "cloud-prepare":
        key(folder / "operator")
        if not config.exists():
            shutil.copyfile("infra/cloud/operator.example.tfvars", config)
        print(f"Заполните {config.relative_to(ROOT)} и положите service-account.json в тот же каталог.")
        return
    credentials = folder / "service-account.json"
    if not config.is_file() or not credentials.is_file():
        sys.exit(f"Сначала make cloud-prepare V={version} и настройка отдельного учебного каталога.")
    if credentials.stat().st_mode & 0o077:
        sys.exit(f"Выполните chmod 600 {credentials.relative_to(ROOT)}")
    os.environ["YC_SERVICE_ACCOUNT_KEY_FILE"] = str(credentials)
    init("cloud", folder)
    destroy = "destroy" in action
    plan = folder / ("destroy.tfplan" if destroy else "create.tfplan")
    if action in ("cloud-plan", "cloud-destroy-plan"):
        # После ошибки plan старый файл не должен попасть в apply.
        plan.unlink(missing_ok=True)
        terraform("cloud", "plan", "-input=false", "-no-color", "-var-file=" + str(config),
                  "-var=release=" + version, "-var=ssh_public_key=" + key(folder / "operator"),
                  *(["-destroy"] if destroy else []), "-out=" + str(plan))
        print("Просмотрите план. Подтверждение требуется отдельно.")
    elif action in ("cloud-apply", "cloud-destroy"):
        if not plan.is_file():
            sys.exit("Отсутствует сохранённый план этой операции.")
        terraform("cloud", "apply", "-input=false", "-no-color", str(plan))
        plan.unlink()
        if destroy:
            (folder / "machines.json").unlink(missing_ok=True)
        else:
            machines = json.loads(terraform("cloud", "output", "-json", "machines", capture=True))
            write_json(folder / "machines.json", machines)
            print("Проверьте SSH-ключи обеих машин перед deploy. См. docs/CLOUD.md.")
