"""Build a third-party notice file using the installed build environment."""
from importlib.metadata import distributions
import json
from pathlib import Path
import sysconfig


def notices(root, work):
    sections = [(root/"THIRD_PARTY.md").read_text(encoding="utf-8")]
    def include(path):
        sections.append(Path(path).read_text(encoding="utf-8", errors="replace"))
    stdlib = Path(sysconfig.get_path("stdlib"))
    for path in (stdlib/"LICENSE.txt", stdlib.parent/"LICENSE.txt"):
        if path.exists():
            include(path)
            break
    include(root/"docs/proxy-tools-LICENSE.txt")
    for dist in sorted(distributions(), key=lambda d:d.name.lower()):
        sections.append(f"Python package {dist.name} {dist.version}")
        licenses = [p for p in dist.files or [] if p.name.lower().startswith(("license", "copying","notice"))
                    and ".dist-info/" in str(p) and p.suffix not in (".py", ".pyc")]
        if not licenses:
            sections.append(dist.metadata.get("License-Expression") or dist.metadata.get("License") or "Check upstream distribution")
        for path in licenses:
            include(dist.locate_file(path))
    modules = root/"frontend"
    packages = json.loads((modules/"package-lock.json").read_text())["packages"]
    for path, meta in packages.items():
        if not path or meta.get("dev"):
            continue
        sections.append(f"{path[13:]} {meta['version']} {meta.get('license','')}")
        for file in (modules/path).iterdir():
            if file.is_file() and file.name.lower().startswith(("license","copyright","notice")):
                include(file)
    dest = work/"THIRD-PARTY.txt"
    dest.write_text("\n\n".join(sections), encoding="utf-8")
    return dest
