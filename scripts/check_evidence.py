"""Сверка опубликованных журналов, метаданных образов и ответов API."""
import json
import re
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
PRIVATE_NETWORKS = [IPv4Network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def check(condition, label):
    if not condition:
        raise SystemExit(f"Не совпало: {label}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_requests(log, label, version, pods):
    requests = [line for line in log.splitlines() if line.startswith("GET ")]
    check(len(requests) == len(pods) + 2, f"{label}, число ответов")
    nodes = {}
    direct = {}
    for line in requests:
        match = re.fullmatch(r"GET (cp|worker)\s+-> ([\d.]+):(30081|8080)\s+HTTP 200  (\w+)  (\S+)", line)
        check(match, f"{label}, запрос {line}")
        node, ip, port, release, pod = match.groups()
        check(release == version and pod in pods, f"{label}, ответ {pod}")
        try:
            address = IPv4Address(ip)
        except ValueError:
            raise SystemExit(f"{label}, неверный IPv4-адрес {ip}") from None
        check(any(address in net for net in PRIVATE_NETWORKS), f"{label}, внутренний адрес")
        if port == "30081":
            nodes[node] = ip
        else:
            check(node == "cp", f"{label}, источник запроса к поду")
            direct[pod] = ip
    check(set(nodes) == {"cp", "worker"} and len(set(nodes.values())) == 2, f"{label}, NodePort")
    check(direct == pods, f"{label}, адреса подов")
    check(set(nodes.values()).isdisjoint(pods.values()), f"{label}, адреса узлов")
    return len(requests)


def verify(folder, spec, target, revision, platform):
    version = spec["version"]
    count = spec["replicas"]
    label = f"{target} / {version}"
    log = (folder / "verify.txt").read_text(encoding="utf-8")
    check(log.startswith(f"ITMO IaC   {label}   "), f"{label}, заголовок")
    check(f"PASS  {label}   2 Ready   {count} replicas   6 user logins" in log, label)
    nodes = re.findall(r"^(cp|worker)\s+Ready\s", log, re.M)
    check(sorted(nodes) == ["cp", "worker"], f"{label}, узлы")
    rows = re.findall(r"^(cp|worker)\s+(\w+)\s+OK\s+(\w+)\s+2\s+(\d+)\s+(yes|no)$", log, re.M)
    expected = []
    for user in spec["users"]:
        name = user["name"]
        for node in nodes:
            expected.append((node, name, name, str(count), "yes" if name == "admin" else "no"))
    check(sorted(rows) == sorted(expected), f"{label}, пользователи и RBAC")

    pod_lines = [line for line in log.splitlines() if line.startswith("pod/")]
    check(len(pod_lines) == count, f"{label}, число реплик")
    pods = {}
    for line in pod_lines:
        match = re.match(r"pod/(\S+)\s+1/1\s+Running\s+.*?\s+([\d.]+)\s+worker\s", line)
        check(match, f"{label}, готовность пода")
        name, ip = match.groups()
        pods[name] = ip
    check(len(pods) == len(set(pods.values())) == count, f"{label}, разные поды и адреса")
    request_count = verify_requests(log, label, version, pods)

    image = read_json(folder / "image.json")
    deployment = (folder / "deployment.yml").read_text(encoding="utf-8")
    check(image["platform"] == platform, f"{label}, платформа")
    check(image["tag"].endswith(f":{version}-{revision}"), f"{label}, ревизия")
    check(image["tag"] in deployment and f"replicas: {count}" in deployment, f"{label}, Deployment")
    check(all(image[key] in log for key in ("tag", "id", "sha256")), f"{label}, образ")
    if version == "v2":
        if target == "cloud":
            responses = [read_json(folder / "application-response.json")]
        else:
            responses = read_json(folder / "browser-responses.json")
            check(len(responses) == 5 and {r["pod"] for r in responses} == set(pods), "браузер v2")
        for body in responses:
            check(body["pod"] in pods and body["status"] == "ok", f"{label}, ответ API")
            check(body["version"] == version and body["revision"] == revision, f"{label}, версия API")
    print(f"{label} — узлов {len(nodes)}, подов {count}, входов {len(rows)}, HTTP 200 {request_count}")


def main():
    for version in ("v1", "v2"):
        spec = read_json(ROOT / "versions" / f"{version}.json")
        verify(EVIDENCE / f"cloud-{version}", spec, "cloud", "74edaad0fecb", "linux/amd64")
        verify(EVIDENCE / "reviewed" / version, spec, "local", "66196f274a7d", "linux/arm64")


if __name__ == "__main__":
    main()
