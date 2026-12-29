"""Resolve installed team defaults and optional project constraints without writing files."""
import hashlib
import json
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULTS = HERE.parent / "templates/TEAM.md" if HERE.parts[-2:] == ("core", "scripts") else HERE / "TEAM.md"
# Exact stock templates only, after universal newline conversion. Unknown files are local policy.
LEGACY = {
    "d0f31b795c6b94d1176d4b3250b54842a875e60e3f8794a4d46ac0ef763435c7": "0.3-0.5",
    "e649c9a9c5110011b866f6ce9cb3aa5127e5895443978f9d72b9b20b06f263f5": "0.6.0",
    "c5f33f6f053d9c571af532741861a1c3aa8b00d59cd8db1d9f6ab08f1fbb70dc": "0.6.1",
}
WORKERS = {
    "dev": {"2ac8f167d1059719f61d559ef9c1f9f86d0e64599bb92bdc2bd3de5295ed0149"},
    "qa": {"c921005bc903a473e12bfa5167f634788ba8acd5f929c065725496e145a3182f",
           "d741fb84614e5f77fbb4aa8532b104b9358ca10b94e267c5a183336ecc49d58f"},
    "reviewer": {"0ff492cf6936bc3ea8472c3b325bc6c58c5319a0a4864a1cc64fd4a8130c0c8c",
                 "08f494ef089204dd6c9b61ff8bd57db2eaba38bb8552f4b07b7d3f84613fbfe0"},
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def optional(path):
    if path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError(f"Unsafe project path: {path}")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Unsafe project file: {path}")
    return path.read_text(encoding="utf8")


def resolve(root=None):
    folder = (root or Path.cwd()).resolve() / ".agentwhale"
    default = DEFAULTS.read_text(encoding="utf8")
    legacy = optional(folder / "TEAM.md")
    version = LEGACY.get(digest(legacy)) if legacy is not None else None
    custom = legacy is not None and version is None
    extra = optional(folder / "overrides.md")
    policy = tomllib.loads(optional(folder / "policy.toml") or "")
    if set(policy) - {"chat_approvals"} or type(policy.get("chat_approvals", True)) is not bool:
        raise ValueError("Expected only chat_approvals = true or false in .agentwhale/policy.toml")
    project = optional(folder / "project.md")
    layers = [("plugin", default)]
    if custom:
        layers.append(("project TEAM.md", legacy))
    if extra:
        layers.append(("project overrides.md", extra))
    text = "\n\n".join(f"## {name}\n\n{value}" for name, value in layers)
    # Custom legacy rules can reserve all merges for the owner. Never infer consent from prose.
    chat = not custom and policy.get("chat_approvals", True)
    return dict(sources=[name for name, _ in layers], legacy_template=version,
                chat_approvals=chat, fingerprint=digest(json.dumps([text, chat, project])), text=text)


def summary():
    result = resolve()
    result.pop("text")
    return result


if __name__ == "__main__":
    print(json.dumps(resolve(), indent=2))
