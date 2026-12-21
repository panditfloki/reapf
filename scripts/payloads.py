"""Resolve a specific build and fingerprint only the named layers."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import os
import stat

from engines import Problem
from resolve_target import resolve

NATIVE = {"mach-o-or-fat-candidate", "pe-or-dos-candidate", "elf"}
EXCLUDED = {".git", ".venv", "__pycache__", "node_modules", ".agents", ".cache",
            ".idea", "outputs", ".DS_Store", ".env", ".env.local"}
LIMIT = 20000


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise Problem(f"Expected a regular file: {path.name}")
    h = sha256()
    before = path.stat()
    with path.open("rb") as file:
        for buf in iter(lambda: file.read(1024 * 1024), b""):
            h.update(buf)
    after = path.stat()
    if (before.st_ino, before.st_mtime_ns, before.st_size) != (after.st_ino, after.st_mtime_ns, after.st_size):
        raise Problem("File changed while reading. Select a stable input.")
    return h.hexdigest()


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def select(target, roots=()):
    result = resolve(target, roots)
    if result["status"] != "resolved":
        raise Problem(json.dumps(result, ensure_ascii=False))
    return result["candidates"][0]


def walk(root, source):
    def onerror(error):
        raise error

    for folder, dirs, files in os.walk(root, onerror=onerror):
        for name in sorted(dirs + files):
            path = Path(folder) / name
            if source and (name in EXCLUDED or name.startswith(".env.")):
                if name in dirs:
                    dirs.remove(name)
                continue
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise Problem(f"Select a narrower regular input. Link or special file: {path.relative_to(root)}")
            if stat.S_ISREG(mode):
                yield path


def snapshot(item, kind, function):
    target = Path(item["resolved_path"])
    base = target if target.is_dir() else target.parent
    bundle = item["kind"] == "macos-app-bundle"
    artifacts = item["artifacts"]
    primary = next((a for a in artifacts if a["format_hint"] in NATIVE), None)
    asar = next((a for a in artifacts if a["format_hint"] == "asar-candidate"), None)
    js = item.get("javascript_root") or (asar and asar["path"])
    if not bundle and (target.is_dir() or (artifacts and artifacts[0]["format_hint"] == "javascript")):
        js = str(target)
    if kind == "auto":
        if function:
            kind = "native"
        elif (bundle and js) or asar:
            if bundle and item.get("javascript_root") and asar:
                raise Problem("Both app and app.asar are present. Select the exact JavaScript path.")
            kind = "javascript"
        elif primary:
            kind = "native"
        elif (target.is_dir() and not bundle) or target.suffix.lower() in {".py", ".rs", ".java", ".go", ".js", ".ts", ".c", ".cpp", ".cjs", ".mjs", ".swift"}:
            kind = "source"
        else:
            kind = "inventory"
    if kind == "combined" and (not bundle or not function or not primary or not js or (asar and item.get("javascript_root"))):
        raise Problem("Combined analysis needs one app with a single JS layer, a native executable and a known function.")
    if function and kind not in ("native", "combined"):
        raise Problem("Select native analysis to study a named function.")
    if kind == "javascript" and not js:
        raise Problem("No JavaScript input identified. Select a specific file or package.")
    if kind == "native" and not primary:
        raise Problem("No native candidate found. Supply the exact native file.")
    if kind == "source" and bundle:
        raise Problem("Select the relevant source folder inside the package.")
    source = kind == "source" or (kind == "inventory" and target.is_dir() and not bundle)
    selected = {}
    size = 0

    def add(path, layer):
        nonlocal size
        if path.resolve() != path or not path.is_relative_to(base):
            raise Problem("Payload path crosses a symbolic link or selected boundary")
        label = str(path.relative_to(base))
        count = path.stat().st_size
        size += count
        if len(selected) >= LIMIT or size > (2 << 30):
            raise Problem("Selected payloads exceed 20,000 files or 2 GiB. Select a smaller component.")
        selected[label] = {"layer": layer, "bytes": count, "sha256": digest(path)}

    if bundle:
        plist = target / "Contents/Info.plist"
        if plist.exists():
            add(plist, "metadata")
        for part in artifacts:
            add(Path(part["path"]), "javascript" if part is asar else "executable")
        if item.get("javascript_root"):
            tree = Path(item["javascript_root"])
            if tree.resolve() != tree:
                raise Problem("The app resource tree is a link. Select a physical input.")
            for path in walk(tree, False):
                add(path, "javascript")
    elif target.is_dir():
        for path in walk(target, source):
            add(path, "source" if source else "javascript")
    else:
        add(target, "executable" if primary else kind)
    if not selected:
        raise Problem("No regular payloads in the selected scope.")
    scope = ("bundle metadata, main executable and packaged JS if present" if bundle else
             "selected source files with exclusions" if source and target.is_dir() else
             "selected directory" if target.is_dir() else "one file")
    manifest = {"scope": scope, "files": selected}
    if source and target.is_dir():
        manifest["excluded_names"] = sorted(EXCLUDED) + [".env.*"]
    path = Path(js) if kind == "javascript" else Path(primary["path"]) if kind == "native" else target
    inputs = {"javascript": str(js), "native": primary["path"]} if kind == "combined" else {kind: str(path)}
    return {"target": str(target), "kind": item["kind"], "bundle": item.get("bundle", {}),
            "hints": item.get("hints", []), "route": kind, "inputs": inputs,
            "function": function, "build": fingerprint(manifest), "manifest": manifest}


def delta(a, b):
    left, right = a["files"], b["files"]
    changes = []
    unchanged = set()
    for file in sorted(left.keys() | right.keys()):
        x, y = left.get(file), right.get(file)
        layer = (x or y)["layer"]
        if x == y:
            unchanged.add(layer)
            continue
        changes.append({"file": file, "layer": layer,
                        "change": "added" if not x else "removed" if not y else "modified"})
    layers = {c["layer"] for c in changes}
    return {"changes": changes, "unchanged_layers": sorted(unchanged - layers),
            "changed_layers": sorted(layers), "same_scope": a["scope"] == b["scope"]}
