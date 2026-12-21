#!/usr/bin/env python3
"""Read-only app-name/path resolution. Never launches, extracts, installs or modifies targets."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import sys
import unicodedata
from xml.parsers.expat import ExpatError

sys.dont_write_bytecode = True


def normalized(value: str) -> str:
    # Accent marks and vowel signs can distinguish entirely different names.
    return unicodedata.normalize("NFC", value.strip().casefold())


def loose(value: str) -> str:
    return "".join(c for c in normalized(value)
                   if c.isalnum() or unicodedata.category(c).startswith("M"))


def file_hint(path: Path) -> str:
    with path.open("rb") as handle:
        magic = handle.read(16)
    if magic[:4] in (b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca", b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca"):
        return "mach-o-or-fat-candidate"
    if magic.startswith(b"\x7fELF"):
        return "elf"
    if magic.startswith(b"MZ"):
        return "pe-or-dos-candidate"
    if magic.startswith(b"PK"):
        return "android-package-candidate" if path.suffix.lower() == ".apk" else "zip-container"
    if path.suffix.lower() == ".asar":
        return "asar-candidate"
    if path.suffix.lower() in (".js", ".cjs", ".mjs"):
        return "javascript"
    if path.suffix.lower() in (".har", ".pcap", ".pcapng"):
        return "network-capture-candidate"
    return "unknown"


def read_plist(path: Path) -> dict:
    with path.open("rb") as handle:
        data = handle.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise ValueError("Info.plist exceeds the 1 MiB metadata limit")
    result = plistlib.loads(data)
    if not isinstance(result, dict):
        raise ValueError("Info.plist is not a dictionary")
    return result


def describe(path: Path, with_hash: bool) -> dict:
    real = path.resolve(strict=True)
    if not real.is_dir() and not real.is_file():
        raise ValueError("Target must be a regular file or directory")
    result = {"path": str(path.absolute()), "resolved_path": str(real), "kind": "directory" if real.is_dir() else "file", "hints": [], "artifacts": []}
    payloads = []
    if real.is_dir() and real.suffix.lower() == ".app":
        result["kind"] = "macos-app-bundle"
        info_path = real / "Contents/Info.plist"
        if info_path.is_file():
            if not info_path.resolve().is_relative_to(real):
                raise ValueError("Bundle metadata symlink leaves the selected app")
            info = read_plist(info_path)
            result["bundle"] = {}
            for key in ("CFBundleIdentifier", "CFBundleDisplayName", "CFBundleName", "CFBundleShortVersionString", "CFBundleVersion"):
                if key not in info:
                    continue
                if isinstance(info[key], (str, int, float, bool)):
                    result["bundle"][key] = info[key]
                else:
                    result["hints"].append("invalid-metadata-type:" + key)
            executable = info.get("CFBundleExecutable")
            if isinstance(executable, str) and executable and Path(executable).name == executable and executable not in (".", ".."):
                main = real / "Contents/MacOS" / executable
                if main.is_file() and main.resolve().is_relative_to(real):
                    payloads.append(main)
        else:
            result["hints"].append("bundle-metadata-missing")
        asar = real / "Contents/Resources/app.asar"
        app_tree = real / "Contents/Resources/app"
        if asar.is_file() and asar.resolve().is_relative_to(real):
            result["hints"].append("electron-asar-candidate")
            payloads.append(asar)
        marker = app_tree / "package.json"
        if marker.is_file() and marker.resolve().is_relative_to(real) and app_tree.resolve().is_relative_to(real):
            result["hints"].append("packaged-javascript-tree")
            result["javascript_root"] = str(app_tree)
    elif real.is_dir():
        markers = [name for name in ("package.json", "pyproject.toml", "Cargo.toml", "go.mod", ".git") if (real / name).exists()]
        result["project_markers"] = markers
        if "package.json" in markers:
            result["hints"].append("javascript-project-or-package")
        result["hints"].append("confirm-source-versus-shipped-artifact")
    else:
        payloads.append(real)
    for payload in payloads:
        item = {"path": str(payload), "bytes": payload.stat().st_size, "format_hint": file_hint(payload)}
        if with_hash:
            with payload.open("rb") as handle:
                digest = hashlib.sha256()
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            item["sha256"] = digest.hexdigest()
        result["artifacts"].append(item)
    return result


def app_candidates(roots: list[Path], query: str):
    exact, partial, seen = [], [], set()
    needle = normalized(Path(query).stem if query.lower().endswith(".app") else query)
    if not needle:
        return [], False
    for root in roots:
        try:
            entries = list(root.iterdir())
        except OSError:
            continue
        # Inspect only one level of category folders such as Applications/Utilities.
        for entry in entries[:]:
            if entry.is_dir() and entry.suffix.lower() != ".app" and not entry.name.startswith(".") and not entry.is_symlink():
                try:
                    entries.extend(entry.iterdir())
                except OSError:
                    pass
        for entry in entries:
            if entry.suffix.lower() != ".app" or not entry.is_dir():
                continue
            if entry.is_symlink():
                continue
            key = str(entry.resolve())
            if key in seen:
                continue
            seen.add(key)
            name = normalized(entry.stem)
            if name == needle:
                exact.append(entry)
            elif loose(needle) and loose(needle) in loose(name):
                partial.append(entry)
    return sorted(exact or partial, key=lambda p: str(p).casefold()), bool(exact)


def resolve(target: str, search_roots=(), sha256=False) -> dict:
    explicit = os.path.isabs(target) or os.sep in target or target.startswith((".", "~"))
    roots = [Path(p).expanduser() for p in search_roots] or [
        Path("/Applications"), Path.home() / "Applications", Path("/System/Applications")]
    if explicit:
        supplied = Path(target).expanduser()
        candidates, exact = ([supplied] if supplied.exists() else []), True
    else:
        # Bare names always mean an app. Use ./name to select a local file.
        candidates, exact = app_candidates(roots, target)
    report = {"requested": target, "read_only": True,
              "searched_roots": [] if explicit else list(map(str, roots)),
              "status": "not_found", "candidates": []}
    if candidates:
        report["status"] = "resolved" if len(candidates) == 1 else "ambiguous"
        if not exact:
            report["status"] = "ambiguous"
            report["reason"] = "Only approximate matches. Confirm a specific path."
        if report["status"] == "ambiguous":
            report["candidates"] = [{"path": str(p.absolute())} for p in candidates]
            return report
        for candidate in candidates:
            try:
                report["candidates"].append(describe(candidate, sha256))
            except (OSError, ValueError, plistlib.InvalidFileException, ExpatError, RuntimeError) as error:
                report["candidates"].append({"path": str(candidate), "error": str(error)})
                if len(candidates) == 1:
                    report["status"] = "unreadable"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="App name or explicit local path (use ./ for a relative filename)")
    parser.add_argument("--search-root", action="append", default=[])
    parser.add_argument("--sha256", action="store_true")
    args = parser.parse_args()
    report = resolve(args.target, args.search_root, args.sha256)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "resolved" else 2


if __name__ == "__main__":
    raise SystemExit(main())
