#!/usr/bin/env python3
"""Local, static case work for REAPF. Every command prints one JSON object."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import casework
import engines
from engines import Problem, safe_dir, configuration, inventory, VERSION
from payloads import select, snapshot, delta, digest
from resolve_target import resolve


def summarize(record, state, folder, route):
    filename = f"engine-{route}/result.json"
    state["evidence"][route] = {
        "format": record["evidence_format"], "id": record["evidence_id"],
        "operation": record["operation"], "provider": record["provider"],
        "sha256": digest(folder / filename),
    }
    state["completed"].append(filename)
    notes = state["observations"]
    if route == "native":
        ident = record["subject"]["identity"]
        notes.append(f"Ghidra 12.2 recovered {state['function']} from {ident['format']} ({ident['architecture']}).")
        code = record["normalized_result"].strip()
        state["pseudocode"] = code[:4000]
        if len(code) > 4000:
            notes.append("Pseudocode excerpt only. Read the complete record for the full function.")
    else:
        result = record["normalized_result"]
        stats, ipc = result["statistics"], result["summary"]["ipc"]
        notes.append(f"Scripts parsed: {stats['parsed_javascript_files']}. "
                     f"Renderer requests matched to handlers: {ipc['paired_renderer_transmissions']}.")
        for key in ("parse_failures", "skipped_javascript_files", "invalid_utf8_files"):
            if stats.get(key):
                state["pending"].append(f"Incomplete JavaScript coverage. {key} = {stats[key]}")
        for node in result["graph"]["nodes"]:
            if node["kind"] != "ipc-channel":
                continue
            for obs in node["observations"]:
                props = obs["properties"]
                loc = obs["evidence"].get("location", {}).get("value") or {}
                if props.get("channel") and loc.get("source") and loc.get("start"):
                    notes.append(f"{str(props['channel'])[:100]} · {props.get('operation')} · "
                                 f"{str(loc['source'])[:180]}:{loc['start']['line']}")
                if len(notes) >= 15:
                    notes.append("Additional observations may be present in the full record.")
                    return


def run(args):
    item = select(args.target, args.search_root)
    question = casework.plain(args.question, 1600)
    function = casework.plain(args.function, 256) if args.function else None
    info = snapshot(item, args.kind, function)
    out = Path(os.path.abspath(Path(args.out).expanduser()))
    target = Path(info["target"])
    if out.is_relative_to(target):
        raise Problem("Use a case directory outside the selected target.")
    out = safe_dir(out, create=True)
    config = configuration()
    tools = inventory(config)
    folder, state, _ = casework.start(out, info, question, tools["versions"])
    for route, input_path in state["inputs"].items():
        if route == "source":
            state["pending"].append("Read relevant source and record the interpretation with file and line evidence.")
        elif route == "inventory":
            state["pending"].append("Inventory only. Choose the relevant format-specific reader.")
        elif route == "native" and not function:
            state["pending"].append("Select one relevant function from source or known symbols for native analysis.")
        elif tools["missing"][route]:
            state["blockers"].extend(f"{route}: {msg}" for msg in tools["missing"][route])
        else:
            try:
                work = safe_dir(folder / ("engine-" + route), create=True)
                path = Path(input_path)
                sha = digest(path) if route == "native" else None
                record = engines.analyze(config, route, path, function, work, sha, out / ".reapf-cache")
                check = snapshot(select(str(target)), state["route"], function)
                if check["build"] != state["build"] or check["inputs"] != state["inputs"]:
                    state["blockers"].append("Input changed during analysis. Recheck this build.")
                    break
                summarize(record, state, folder, route)
                casework.checkpoint(folder, state)
            except (Problem, ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError) as exc:
                state["blockers"].append(f"{route}: {str(exc)[:500]}")
    limited = state["blockers"] or state["pending"]
    state["status"] = "partial" if limited else "complete"
    state["next_action"] = ("Review the outstanding items before drawing a conclusion." if limited else
                            "Answer from the saved sources and distinguish inference from static evidence.")
    casework.checkpoint(folder, state)
    return casework.compact(folder, state)


def compare(args):
    a, left = casework.read_case(args.first)
    b, right = casework.read_case(args.second)
    result = delta(left, right)
    changes = result.pop("changes")
    result.update(status="compared", first=a["build"], second=b["build"], change_count=len(changes),
                  changes=changes[:100], truncated=len(changes) > 100, first_status=a["status"],
                  second_status=b["status"], comparable_scope=result["same_scope"] and a["kind"] == b["kind"],
                  note="Saved payloads only. A byte difference does not establish changed behavior.")
    return result


def revisit(args):
    folder = safe_dir(args.case)
    item = select(args.target, args.search_root)
    state, manifest, stale = casework.validate(folder, item, configuration())
    if stale:
        return stale
    if args.command == "resume":
        return casework.compact(folder, state)
    if state["status"] not in ("complete", "partial"):
        raise Problem("An interrupted case requires inspection before editing.")
    if folder.is_relative_to(Path(item["resolved_path"])):
        raise Problem("The case must be outside the selected input.")
    lock = folder / ".editing"
    # Avoid silently replacing an update from another chat.
    with lock.open("x"):
        try:
            if casework.read_case(folder)[0] != state:
                raise Problem("Case changed. Read the latest checkpoint first.")
            if sys.stdin.isatty():
                raise Problem("Supply the annotation on standard input.")
            data = sys.stdin.read(8193)
            if len(data) > 8192:
                raise Problem("Annotation is too large.")
            if args.command == "record":
                casework.annotate(folder, state, manifest, json.loads(data))
            else:
                if args.build != state["build"] or not args.confirmed:
                    raise Problem("Confirm the redacted summary belongs to this exact build.")
                if "summary" in state:
                    raise Problem("Summary is already attached. Keep this case and start another for a revised note.")
                state["summary"] = {"source": "ARTEX", "verified": False, "build": state["build"],
                                    "text": casework.plain(data.strip(), 800), "date": casework.now()}
                casework.checkpoint(folder, state)
        finally:
            lock.unlink()
    return casework.compact(folder, state)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    commands = p.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Analyze the included synthetic Notes example")
    demo.add_argument("--out", required=True)
    demo.set_defaults(target=str(engines.HERE / "examples/notes"), kind="javascript", function=None,
                      question="Where does the demo send the CSV?", search_root=[])
    doctor = commands.add_parser("doctor", help="Check the configured tools without inspecting an app")
    doctor.add_argument("--work", required=True, help="Project-owned directory for temporary checks")
    for name in ("resolve", "analyze", "resume", "record", "attach"):
        c = commands.add_parser(name)
        if name in ("resume", "record", "attach"):
            c.add_argument("case")
        c.add_argument("target", help="App name or explicit path. Use ./ for local filenames.")
        c.add_argument("--search-root", action="append", default=[])
        if name == "analyze":
            c.add_argument("--out", required=True)
            c.add_argument("--kind", default="auto", choices=("auto", "source", "inventory", "javascript", "native", "combined"))
            c.add_argument("--function")
            c.add_argument("--question", default="Which components and entry points are present?")
        elif name == "attach":
            c.add_argument("--confirmed", action="store_true")
            c.add_argument("--build", required=True)
    diff = commands.add_parser("compare")
    diff.add_argument("first")
    diff.add_argument("second")
    return p


def main():
    os.umask(0o077)
    args = parser().parse_args()
    try:
        if args.command == "doctor":
            result = engines.doctor(configuration(), safe_dir(args.work, create=True))
            result["status"] = "partial" if any(result["missing"].values()) else "ready"
        elif args.command == "resolve":
            result = resolve(args.target, args.search_root)
        elif args.command in ("analyze", "demo"):
            result = run(args)
        elif args.command == "compare":
            result = compare(args)
        else:
            result = revisit(args)
    except (Problem, OSError, KeyError, ValueError, AttributeError, TypeError, RuntimeError) as error:
        result = {"status": "error", "message": str(error)[:700]}
        if isinstance(error, Problem) and str(error).startswith('{"requested":'):
            result = json.loads(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] in {"complete", "ready", "resolved", "compared"}:
        return 0
    return 3 if result["status"] in {"partial", "in_progress", "recheck_required"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
