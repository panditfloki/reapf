#!/usr/bin/env python3
"""Install this REAPF skill under a chosen project's .agents/skills directory."""
from pathlib import Path
import argparse
import datetime
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "scripts"))
import engines

FILES = (
    "SKILL.md", "agents/openai.yaml", "references/app-workflow.md", "references/tools.md",
    "scripts/reapf.py", "scripts/casework.py", "scripts/payloads.py", "scripts/engines.py",
    "scripts/resolve_target.py", "LICENSE",
    "examples/notes/package.json", "examples/notes/main.cjs", "examples/notes/renderer.js",
    "examples/notes/csv.cjs", "examples/notes/preload.cjs", "examples/notes/index.html",
)


def install(args):
    home = engines.safe_dir(args.project)
    if home in (Path.home().resolve(), Path(home.anchor)) or os.path.ismount(home):
        raise engines.Problem("Select the project root, not a personal profile or volume root.")
    dest = home / ".agents/skills/reapf"
    if dest.resolve() != dest or dest.is_symlink():
        raise engines.Problem("Refusing a linked skill destination or parent.")
    if dest.exists() and not dest.is_dir():
        raise engines.Problem("The installation path is occupied.")
    toolkit = args.toolkit
    if toolkit is None and (BASE / "runtimes/reapf-v4").is_dir():
        toolkit = BASE
    cfg = engines.toolkit_config(toolkit) if toolkit else {}
    for key in ("rea", "node", "jdk", "ghidra"):
        override = getattr(args, key)
        if override:
            cfg[key] = str(override.expanduser().resolve(strict=True))
    if not cfg and (dest / "local.json").is_file():
        cfg = engines.read_json(dest / "local.json", 16384)
    if set(cfg) - {"rea", "node", "jdk", "ghidra"} or any(
            not isinstance(x, str) or not Path(x).is_absolute() for x in cfg.values()):
        raise engines.Problem("Invalid local configuration. Pass explicit trusted runtime paths.")
    status = engines.inventory(cfg)
    if args.require_engines and any(status["missing"].values()):
        raise engines.Problem("Missing local engine files: " + json.dumps(status["missing"]))
    artifacts = {}
    for file in FILES:
        path = BASE / file
        if path.resolve() != path or not path.is_file():
            raise engines.Problem(f"Invalid or missing package file: {file}")
        artifacts[file] = path.read_bytes()
    artifacts["local.json"] = (json.dumps(cfg, sort_keys=True, indent=2) + "\n").encode()
    result = {"skill": "reapf", "version": engines.VERSION, "path": str(dest), "inventory": status}
    if dest.exists():
        if all((dest / n).resolve() == (dest / n) and (dest / n).is_file() and
               (dest / n).read_bytes() == data for n, data in artifacts.items()):
            return {**result, "status": "unchanged"}
        if not args.replace:
            raise engines.Problem("An existing local skill differs. Review it first. --replace keeps a backup.")
    if args.plan:
        return {**result, "status": "would_replace" if dest.exists() else "would_install"}
    engines.safe_dir(dest.parent, create=True)
    stage = Path(tempfile.mkdtemp(prefix=".reapf-new-", dir=dest.parent))
    for name, data in artifacts.items():
        file = stage / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    old = None
    if dest.exists():
        backups = engines.safe_dir(home / ".reapf-backups", create=True)
        old = backups / ("reapf-" + datetime.datetime.now().strftime("%Y%m%dT%H%M%S%f"))
        os.rename(dest, old)
        result["backup"] = str(old)
    try:
        os.rename(stage, dest)
    except OSError:
        if old and not dest.exists():
            os.rename(old, dest)
        raise
    return {**result, "status": "installed"}


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="Existing, writable project root")
    parser.add_argument("--toolkit", type=Path, help="Local toolkit with the v4 runtimes")
    for name, desc in (("node", "Node executable"), ("rea", "rea-agents package directory"),
                       ("jdk", "Full JDK home"), ("ghidra", "Ghidra installation directory")):
        parser.add_argument("--" + name, type=Path, help=desc)
    parser.add_argument("--require-engines", action="store_true", help="Fail if required engine files are absent")
    parser.add_argument("--plan", action="store_true", help="Show the intended local destination without installing")
    parser.add_argument("--replace", action="store_true", help="Move an existing project copy to a local backup")
    try:
        print(json.dumps(install(parser.parse_args()), indent=2))
    except (engines.Problem, ValueError, OSError) as error:
        parser.exit(2, str(error) + "\n")
