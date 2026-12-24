"""Build deterministic marketplace ZIPs from explicit file lists. No network access."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("pm", "architect", "tech-lead", "dev", "reviewer", "qa", "release")
WORKERS = ("dev", "reviewer", "qa")
COMMON = ("agentwhale.py", "budget.py", "LICENSE", "templates/TEAM.md",
          "templates/project.md", "templates/gate.py", "docs/lessons-learned.md")
POLICIES = ("SECURITY.md", "PRIVACY.md", "TERMS.md")


def content(path):
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
        raise ValueError(f"Unexpected link: {path}")
    data = path.read_bytes()
    return data if path.suffix == ".png" else data.replace(b"\r\n", b"\n")


def bundle(platform, sync=False):
    claude = platform == "claude-code"
    plugin = ROOT / platform
    manifest = ".claude-plugin/plugin.json" if claude else ".codex-plugin/plugin.json"
    init = "skills/init" if claude else "skills/agentwhale-init"
    files = [manifest, "LICENSE", "README.md", f"{init}/SKILL.md"]
    if claude:
        files.extend(f"agents/{r}.md" for r in ROLES)
    else:
        files.extend(f"skills/{r}/SKILL.md" for r in ROLES)
        files.extend(f"agents/{w}.toml" for w in WORKERS)
    generated = {f"{init}/scripts/{f}": f for f in COMMON}
    generated.update({f: f for f in (*POLICIES, "assets/logo.png")})
    if not claude:
        generated["assets/icon.png"] = "assets/icon.png"
        for w in WORKERS:
            src = f"codex/agents/{w}.toml"
            generated[f"{init}/scripts/{src}"] = src
    for dest, source in generated.items():
        path = plugin / dest
        expected = content(ROOT / source)
        if sync:
            if path.is_symlink() or not path.resolve().is_relative_to(plugin):
                raise ValueError(f"Unexpected output path: {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected)
        if not path.is_file() or content(path) != expected:
            raise SystemExit(f"Stale {path}. Run python tools/package.py --sync")
    files.extend(generated)
    package = {name: content(plugin / name) for name in sorted(files)}
    meta = json.loads(package[manifest])
    if meta["name"] != "agentwhale":
        raise ValueError("Unexpected plugin name")
    return meta["version"], package


def build(sync=False):
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    bundles = {k: bundle(k, sync) for k in ("claude-code", "codex")}
    version, = {v for v, _ in bundles.values()}
    if not all(n.isdigit() for n in version.split(".")) or len(version.split(".")) != 3:
        raise ValueError("Expected a numeric major.minor.patch version")
    hashes = []
    for platform, (_, files) in bundles.items():
        path = dist / f"agentwhale-{platform}-{version}.zip"
        with ZipFile(path, "w") as archive:
            for name, data in files.items():
                info = ZipInfo(name)
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
        hashes.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")
    (dist / "SHA256SUMS").write_bytes(("\n".join(hashes) + "\n").encode())
    print(*hashes, sep="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="Refresh committed copies before building")
    build(parser.parse_args().sync)
