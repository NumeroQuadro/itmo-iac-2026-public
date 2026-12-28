#!/usr/bin/env python3
import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import kubernetes_validate
import yaml

from lab import RUN, clean_environment, run
from manifests import render


def check_rbac(objects, users, namespace):
    readers = set(users) - {"admin"}
    roles = {
        ("ClusterRole", "iac-nodes"): {"": {"nodes"}},
        ("Role", "iac-view"): {"": {"pods", "pods/log", "services"}, "apps": {"deployments", "replicasets"}},
    }
    bindings = {
        ("ClusterRoleBinding", "iac-admin"): ("cluster-admin", {"admin"}),
        ("ClusterRoleBinding", "iac-read-nodes"): ("iac-nodes", readers),
        ("RoleBinding", "iac-read"): ("iac-view", readers),
    }
    docs = {(obj["kind"], obj["metadata"]["name"]): obj for obj in objects}
    expected = roles.keys() | bindings.keys()
    assert docs.keys() == expected and len(objects) == len(expected), "Неполный или неожиданный набор RBAC"

    for (kind, name), obj in docs.items():
        if kind in {"Role", "RoleBinding"}:
            assert obj["metadata"]["namespace"] == namespace, name
        if kind.endswith("Binding"):
            role, accounts = bindings[kind, name]
            assert obj["roleRef"]["kind"] == kind.removesuffix("Binding"), name
            assert obj["roleRef"]["name"] == role, name
            assert all(s["kind"] == "User" for s in obj["subjects"]), name
            assert {s["name"] for s in obj["subjects"]} == accounts, name
        else:
            resources = {}
            for rule in obj["rules"]:
                assert set(rule["verbs"]) == {"get", "list", "watch"}, name
                for group in rule["apiGroups"]:
                    resources.setdefault(group, set()).update(rule["resources"])
            assert resources == roles[kind, name], name


def check_version(spec):
    version = spec["version"]
    print(f"\n{version}   {spec['nodes']}   replicas={spec['replicas']}", flush=True)
    users = {u["name"]: u["access"] for u in spec["users"]}
    assert users["admin"] == "admin" and users["developer"] == "read"
    assert len(users) == len(spec["users"]) and list(users.values()).count("admin") == 1
    assert set(spec["nodes"]) == {"cp", "worker"}
    image, sources = render(spec)
    docs = []
    for content in sources.values():
        docs.extend(yaml.safe_load_all(content))
    for obj in docs:
        kubernetes_validate.validate(obj, desired_version="1.35.0", strict=True)
    _, deployment, service, *rbac = docs
    template = deployment["spec"]["template"]
    container = template["spec"]["containers"][0]
    assert service["spec"]["selector"] == deployment["spec"]["selector"]["matchLabels"]
    assert service["spec"]["ports"][0]["targetPort"] == container["ports"][0]["name"]
    assert container["imagePullPolicy"] == "Never" and container["image"] == image
    assert deployment["spec"]["replicas"] == spec["replicas"]
    assert all(container[k]["httpGet"]["path"] == "/api/health" for k in ("readinessProbe", "livenessProbe"))
    check_rbac(rbac, users, deployment["metadata"]["namespace"])
    print(f"Kubernetes 1.35 strict schemas and RBAC: {len(docs)} objects OK", flush=True)
    run("ansible-playbook", "--syntax-check", "-i", "ansible/inventory.example.yml",
        "ansible/site.yml", "-e", f"@versions/{version}.json")


def check_terraform(tmpdir):
    run("terraform", "fmt", "-check", "-recursive", "infra")
    for mode in ("local", "cloud"):
        tf = ["terraform", "-chdir=infra/" + mode]
        env = dict(os.environ, TMPDIR=tmpdir, TF_DATA_DIR=str(RUN / (mode + "-check")))
        if mode == "cloud":
            for test in Path("infra/cloud/tests").glob("*.tftest.hcl"):
                assert test.read_text().startswith('mock_provider "yandex" {}')
        run(*tf, "init", "-input=false", "-backend=false", "-lockfile=readonly", "-no-color", env=env)
        run(*tf, "validate", "-no-color", env=env)
        if mode == "cloud":
            print("Terraform tests using mock_provider only", flush=True)
            run(*tf, "test", "-no-color", env=env)


def main():
    if not __debug__:
        sys.exit("Запустите Python без -O для проверки assert")
    clean_environment()
    run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v")
    run("ansible-inventory", "-i", "ansible/inventory.example.yml", "--graph")
    for path in sorted(Path("ansible").rglob("*.yml")):
        yaml.safe_load(path.read_text())
    common = yaml.safe_load(Path("ansible/group_vars/all.yml").read_text())
    cni = Path("k8s/kube-flannel.yml").read_bytes()
    assert hashlib.sha256(cni).hexdigest() == "bc9e5462c8d09ee79d5bf29cefd9e31a6da109fbdebc358cca957d4ea0328133"
    assert cni.count(b"10.244.0.0/16") == 1 and common["pod_cidr"] == "10.212.0.0/16"
    for obj in yaml.safe_load_all(cni.decode().replace("10.244.0.0/16", common["pod_cidr"])):
        kubernetes_validate.validate(obj, desired_version="1.35.0", strict=True)
    print("Flannel checksum, network and schemas OK", flush=True)
    manifests = sorted(Path("versions").glob("v*.json"))
    assert manifests
    for path in manifests:
        spec = json.loads(path.read_text())
        assert spec["version"] == path.stem
        check_version(spec)
    default_login = run("make", "-n", "login", "V=v2", capture=True)
    assert 'login "local" "v2" "worker" "developer"' in default_login
    run("bash", "-n", "scripts/setup.sh")
    run("bash", "-n", "infra/local/start.sh")
    # На macOS длинный путь к Unix-сокету провайдера мешает запустить Terraform.
    with TemporaryDirectory(prefix="iac-", dir="/tmp") as tmpdir:
        check_terraform(tmpdir)
    print("\nPASS  make check")


if __name__ == "__main__":
    main()
