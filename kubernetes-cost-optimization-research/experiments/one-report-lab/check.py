"""Offline manifest decoding, lab invariants and relative Markdown links."""
import re
import shutil
import subprocess

import yaml

from controller import ARMS, resources
from run import HERE


def check():
    def read(name):
        return yaml.safe_load((HERE/name).read_text())

    nodes = read("kind.yaml")["nodes"]
    assert [node["role"] for node in nodes] == ["control-plane", "worker"]
    assert all(re.fullmatch(r"kindest/node:v1\.35\.0@sha256:[0-9a-f]{64}", n["image"]) for n in nodes)
    target = read("target.yaml")
    stress = read("stress.yaml")["spec"]
    service = read("service.yaml")["spec"]
    assert stress["replicas"] == 2
    assert stress["template"]["spec"]["nodeSelector"] == target["spec"]["nodeSelector"]
    assert service["selector"] == target["metadata"]["labels"]
    assert service["ports"][0]["nodePort"] == nodes[1]["extraPortMappings"][0]["containerPort"]
    assert target["spec"]["containers"][0]["resources"] == resources(100, ARMS[0])
    if shutil.which("kubectl"):
        for name in ("target.yaml", "stress.yaml", "service.yaml"):
            subprocess.run(["kubectl", "label", "--kubeconfig=/dev/null", "--local",
                            "--dry-run=client", "-f", str(HERE/name), "checked=yes",
                            "-o", "name"], check=True)
    for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", (HERE/"README.md").read_text()):
        if "://" not in link and not (HERE/link).exists():
            raise ValueError(f"missing link {link}")


if __name__ == "__main__":
    check()
