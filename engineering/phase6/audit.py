"""Audit public installed package names and versions reachable from the backend requirements."""
import importlib.metadata
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

HERE = Path(__file__).resolve().parent


def resolved():
    versions, visited = {}, set()
    def visit(req, extras=("",)):
        if req.marker and not any(req.marker.evaluate({"extra": extra}) for extra in extras):
            return
        key = canonicalize_name(req.name)
        item = key, tuple(sorted(req.extras))
        if item in visited:
            return
        visited.add(item)
        dist = importlib.metadata.distribution(key)
        if req.specifier and not req.specifier.contains(dist.version, prereleases=True):
            raise ValueError(f"Installed {key} {dist.version} conflicts with {req.specifier}")
        versions[key] = dist.version
        for dep in dist.requires or ():
            visit(Requirement(dep), ("", *req.extras))
    for line in (HERE.parents[1]/"backend"/"requirements.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            visit(Requirement(line))
    return versions


if __name__ == "__main__":
    versions = resolved()
    with tempfile.TemporaryDirectory() as folder:
        pins, report = Path(folder)/"packages.txt", Path(folder)/"audit.json"
        pins.write_text("".join(f"{k}=={v}\n" for k,v in sorted(versions.items())))
        cmd = [sys.executable, *(["-S"] if sys.flags.no_site else []), "-m","pip_audit","--no-deps",
               "--disable-pip","--progress-spinner","off","-r",str(pins),"-f","json","-o",str(report)]
        status = subprocess.run(cmd).returncode
        if not report.exists():
            raise SystemExit(status or 2)
        packages = json.loads(report.read_text())["dependencies"]
        if len(packages) != len(versions):
            raise RuntimeError("Audit returned an incomplete inventory.")
        data = [{"name":p["name"],"version":p.get("version"),"skipped":p.get("skip_reason"),
                 "advisories":[{"id":v["id"],"fix_versions":v["fix_versions"]} for v in p.get("vulns",[])]}
                for p in packages]
        (HERE/"python-audit.json").write_text(json.dumps(data,indent=2)+"\n","utf8")
        raise SystemExit(status)
