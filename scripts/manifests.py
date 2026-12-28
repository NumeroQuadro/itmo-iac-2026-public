import jinja2
import yaml

from lab import ROOT, app_revision


def render(spec):
    root = ROOT / "k8s"
    common = yaml.safe_load((ROOT / "ansible/group_vars/all.yml").read_text())
    templates = jinja2.Environment(loader=jinja2.FileSystemLoader(root), undefined=jinja2.StrictUndefined,
                                   trim_blocks=True, keep_trailing_newline=True)
    revision = app_revision()
    image = f"docker.io/library/iac-demo:{spec['version']}-{revision}"
    ctx = dict(common, **spec, revision=revision, image=image)
    files = {"namespace.yml": (root / "namespace.yml").read_text()}
    for name in ("deployment", "service", "rbac"):
        files[name + ".yml"] = templates.get_template(name + ".yml.j2").render(**ctx)
    return image, files
