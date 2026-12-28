import hashlib
import ipaddress
import json
import re
import time
from datetime import datetime, timezone

from lab import app_revision, run, ssh


def require(test, message):
    if not test:
        raise SystemExit("FAIL: " + message)


def ready(item):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in item["status"]["conditions"])


def verify(hosts, folder, spec, target):
    version = spec["version"]
    revision = app_revision()
    image = f"docker.io/library/iac-demo:{version}-{revision}"
    archive = f"iac-demo-{version}-{revision}.tar"
    print(f"ITMO IaC   {target} / {version}   {datetime.now(timezone.utc).isoformat(timespec='seconds')}", flush=True)

    def remote(node, user, command):
        return run(*ssh(hosts[node], folder, user), "set -eu; " + command, capture=True).strip()

    def kube(command):
        return remote("cp", "admin", "kubectl --request-timeout=12s " + command)

    # SSH может заработать раньше API Kubernetes.
    remote("cp", "admin",
           "for n in $(seq 1 60); do kubectl --request-timeout=4s get --raw=/readyz 2>/dev/null | "
           "grep -qx ok && exit 0; sleep 2; done; exit 1")
    # После рестарта etcd может показывать старый статус. Сначала проверяем NodePort.
    for node, host in hosts.items():
        remote(node, "developer",
               "for n in $(seq 1 60); do curl -fs --max-time 3 "
               f"http://{host['node_ip']}:30081/api/health >/dev/null && exit 0; sleep 2; done; "
               "echo 'NodePort did not become ready' >&2; exit 1")
    remote("cp", "admin", "kubectl wait --for=condition=Ready nodes cp worker --timeout=180s; "
           "kubectl -n demo wait --for=condition=Ready pod -l app=iac-demo --timeout=180s; "
           "kubectl -n demo rollout status deployment/iac-demo --timeout=180s")
    nodes = json.loads(kube("get nodes -o json"))["items"]
    require({n["metadata"]["name"] for n in nodes} == {"cp", "worker"}, "expected 1 CP and 1 worker")
    print("\n$ kubectl get nodes")
    print(kube("get nodes"))
    for node in nodes:
        name = node["metadata"]["name"]
        config = spec["nodes"][name]
        runtime = node["status"]["nodeInfo"]["containerRuntimeVersion"]
        require(ready(node) and runtime.startswith("docker://"), name + ": Ready, Docker")
        labels = node["metadata"]["labels"]
        require(("node-role.kubernetes.io/control-plane" in labels) == (name == "cp"), "node role")
        require(any(a["type"] == "InternalIP" and a["address"] == hosts[name]["node_ip"]
                    for a in node["status"]["addresses"]), "node address")
        cpu, ram = remote(name, "developer", "nproc; awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo").splitlines()
        require(int(cpu) == config["cores"] and 870*config["memory"] <= int(ram) <= 1024*config["memory"],
                "unexpected VM size on " + name)
        cri = remote(name, "labops", "sudo -n crictl version")
        require(re.search(r"RuntimeName:\s+docker\b", cri), "crictl runtime")
        print(f"{name:6}  {cpu} vCPU   {ram} MiB (MemTotal)   {runtime}   CRI=docker")
    print("\n$ kubectl -n demo get deployment,svc,pods -o wide")
    print(kube("-n demo get deployment,svc,pods -o wide"))
    deploy = json.loads(kube("-n demo get deployment iac-demo -o json"))
    require(deploy["spec"]["template"]["spec"]["containers"][0]["image"] == image, "image mismatch")
    require(deploy["status"].get("readyReplicas") == spec["replicas"], "replica count")
    pods = json.loads(kube("-n demo get pods -l app=iac-demo -o json"))["items"]
    # Удаляемые поды ещё могут попадать в список с фазой Running.
    terminating = {p["metadata"]["name"] for p in pods if p["metadata"].get("deletionTimestamp")}
    pods = [p for p in pods if p["metadata"]["name"] not in terminating]
    require(len(pods) == spec["replicas"] and all(ready(p) for p in pods), "pod readiness")
    expected = {p["metadata"]["name"] for p in pods}
    print("\nSSH, без sudo: id -un, docker ps, kubectl auth whoami, kubectl get nodes, kubectl get pods")
    print("Узел     Linux       Docker   Kubernetes   Ноды   Поды   Чтение secrets в kube-system")
    results = set()
    for name in hosts:
        for account in spec["users"]:
            user = account["name"]
            require(user in ("admin", "developer", "trainee", "auditor"), "invalid username")
            result = remote(name, user, """
id -un
id -nG
docker ps --format '{{.ID}}' >/dev/null
kubectl auth whoami -o jsonpath='{.status.userInfo.username}'
echo
kubectl get nodes -o name
kubectl -n demo get pods -l app=iac-demo --field-selector=status.phase=Running -o name
kubectl auth can-i list secrets -n kube-system || test $? = 1
""").splitlines()
            require(result[0] == result[2] == user, f"identity mismatch on {name}/{user}")
            groups = set(result[1].split())
            require("docker" in groups and not ({"sudo", "admin"} & groups), f"Linux groups {name}/{user}")
            require(set(result[3:5]) == {"node/cp", "node/worker"}, "node listing")
            listed = {line.removeprefix("pod/") for line in result[5:-1]}
            require(listed - terminating == expected, "pod listing")
            require(result[-1] == ("yes" if user == "admin" else "no"), "RBAC")
            print(f"{name:8} {user:11} OK       {result[2]:12} 2      {len(expected)}      {result[-1]}")
        other = "trainee" if version == "v2" else "auditor"
        remote(name, "admin", f"if getent passwd {other} >/dev/null; then exit 1; fi")
        results.add(tuple(remote(name, "admin", "docker image inspect --format '{{.Id}}' " + image +
                                 "; sha256sum /opt/iac/" + archive + " | cut -d' ' -f1").splitlines()))
    require(len(results) == 1, "different Docker IDs or archive checksums")
    docker_id, archive_sha = results.pop()
    with (folder / archive).open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == archive_sha, "archive checksum")
    print(f"\n{image}\nDocker ID   {docker_id}\nSHA256 tar  {archive_sha}")

    def check_http(node, address, pod=None):
        for attempt in range(15):
            raw = remote(node, "developer", f"curl -fsS --retry 2 --retry-connrefused --max-time 8 -w '\\n%{{http_code}}' http://{address}/api/health")
            raw, code = raw.rsplit("\n", 1)
            require(code == "200", f"unexpected HTTP {code}")
            body = json.loads(raw)
            if body.get("revision") == revision and body.get("version") == version:
                break
            time.sleep(1)
        require(body.get("status") == "ok" and body.get("revision") == revision and body["version"] == version,
                "HTTP version")
        require(body["node"] == "worker" and body["pod"] in expected and body["namespace"] == "demo", "HTTP pod")
        require(not pod or body["pod"] == pod, "direct Pod IP routing")
        print(f"GET {node:6} -> {address:21} HTTP {code}  {body['version']}  {body['pod']}")

    print("\nNodePort и прямые запросы с control plane к каждой реплике")
    for node, data in hosts.items():
        address = data["node_ip"] + ":30081"
        check_http(node, address)
        page = remote(node, "developer", f"curl -fsS --max-time 8 http://{address}/")
        require("Какая реплика ответила?" in page, "web page")
    for p in pods:
        ip = ipaddress.IPv4Address(p["status"]["podIP"])
        require(ip in ipaddress.ip_network("10.212.0.0/16"), "Flannel subnet")
        check_http("cp", f"{ip}:8080", p["metadata"]["name"])
    print(f"\nPASS  {target} / {version}   2 Ready   {len(expected)} replicas   {len(spec['users'])*2} user logins")
