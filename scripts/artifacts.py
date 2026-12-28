import hashlib
import json
from pathlib import Path
import tarfile

import yaml

from lab import ROOT, app_revision, run, ssh, write_json
from manifests import render


def require(ok, label):
    if not ok:
        raise SystemExit("Не совпадает " + label)


def docker_metadata(archive, image):
    with archive.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    with tarfile.open(archive, "r:") as outer:
        for member in outer.getmembers():
            if member.isfile() and member.name.startswith("blobs/sha256/"):
                with outer.extractfile(member) as stream:
                    calculated = hashlib.file_digest(stream, "sha256").hexdigest()
                require(member.name == "blobs/sha256/" + calculated, "хеш слоя OCI")
        [index] = json.load(outer.extractfile("index.json"))["manifests"]
        require(index["annotations"]["io.containerd.image.name"] == image, "тег индекса OCI")
        require("blobs/" + index["digest"].replace(":", "/") in outer.getnames(), "индекс OCI")
        [entry] = json.load(outer.extractfile("manifest.json"))
        require([image.split("/")[-1]] == entry["RepoTags"], "тег Docker")
        config = outer.extractfile(entry["Config"]).read()
        digest = hashlib.sha256(config).hexdigest()
        require(Path(entry["Config"]).name == digest, "ID образа Docker")
        metadata = json.loads(config)
        with tarfile.open(fileobj=outer.extractfile(entry["Layers"][-1])) as final:
            require(sorted(final.getnames()) == ["srv", "srv/index.html", "srv/server.py"], "состав слоя")
            for name in ("server.py", "index.html"):
                require(final.extractfile("srv/" + name).read() == (ROOT / "app" / name).read_bytes(), name)
    return {"tag": image, "platform": metadata["os"] + "/" + metadata["architecture"],
            "id": index["digest"], "config": "sha256:" + digest,
            "archive": archive.name, "size": archive.stat().st_size,
            "sha256": checksum}


def export(hosts, folder, spec):
    image, sources = render(spec)
    archive = folder / f"iac-demo-{spec['version']}-{app_revision()}.tar"
    metadata = docker_metadata(archive, image)
    for name in hosts:
        docker_id = run(*ssh(hosts[name], folder, "admin"),
                        "docker image inspect --format '{{.Id}}' " + image, capture=True)
        require(docker_id.strip() == metadata["id"], f"ID образа на {name}")
    destination = folder / "export"
    destination.mkdir(exist_ok=True)
    for name, expected in sources.items():
        actual = run(*ssh(hosts["cp"], folder, "labops"), "sudo -n cat /root/" + name, capture=True)
        require(list(yaml.safe_load_all(actual)) == list(yaml.safe_load_all(expected)), name)
        (destination / name).write_text(actual)
    write_json(destination / "image.json", metadata)
    print("Проверены файлы на control plane, ID образа на двух ВМ и код в слое Docker.")
    print("Манифесты и контрольная сумма —", destination.relative_to(ROOT))
