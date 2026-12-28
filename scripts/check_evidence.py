"""Сверка опубликованных журналов, метаданных образов и ответов API."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"


def check(condition, label):
    if not condition:
        raise SystemExit(f"Не совпало: {label}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify(folder, spec, target, revision, platform):
    version = spec["version"]
    count = spec["replicas"]
    label = f"{target} / {version}"
    log = (folder / "verify.txt").read_text(encoding="utf-8")
    check(log.startswith("[redacted]"), f"{label}, пометка журнала")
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

    pods = re.findall(r"^pod/(\S+)\s+1/1\s+Running\s", log, re.M)
    check(len(pods) == len(set(pods)) == count, f"{label}, реплики")
    requests = re.findall(r"^GET (cp|worker)\s+-> \[IP-\d+\]:(\d+)\s+HTTP 200  (\w+)  (\S+)$", log, re.M)
    check(len(requests) == count + 2, f"{label}, число ответов")
    check(all(v == version and pod in pods for _, _, v, pod in requests), f"{label}, ответы подов")
    ports = [node for node, port, _, _ in requests if port == "30081"]
    direct = [pod for _, port, _, pod in requests if port == "8080"]
    check(sorted(ports) == sorted(nodes) and sorted(direct) == sorted(pods), f"{label}, маршруты")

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
    print(f"{label} — узлов {len(nodes)}, подов {count}, входов {len(rows)}, HTTP 200 {len(requests)}")


def main():
    for version in ("v1", "v2"):
        spec = read_json(ROOT / "versions" / f"{version}.json")
        verify(EVIDENCE / f"cloud-{version}", spec, "cloud", "74edaad0fecb", "linux/amd64")
        verify(EVIDENCE / "reviewed" / version, spec, "local", "66196f274a7d", "linux/arm64")


if __name__ == "__main__":
    main()
