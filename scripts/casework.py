"""REAPF case files. A report is a rendering, never the authority for resuming work."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import re
import tempfile

from engines import Problem, inventory, read_json, safe_dir
from payloads import digest, fingerprint, snapshot, delta

SCHEMA = "reapf.case/4"
BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def plain(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or BAD.search(value):
        raise Problem(f"Provide 1 to {limit} characters of plain text without control characters.")
    return value.strip()


def atomic(path, text):
    if path.resolve() != path or path.is_symlink() or (path.exists() and not path.is_file()):
        raise Problem(f"Unsafe output: {path.name}")
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)


def save(path, data):
    atomic(path, json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def quote(text):
    # Indented text keeps untrusted Markdown, links and HTML inert.
    return "\n".join("    " + BAD.sub("", line) for line in str(text).splitlines())


def report(state):
    lines = ["# REAPF · " + state["status"].replace("_", " ").title(), "",
             "## Question", "", quote(state["objective"]), "", "## Build", "",
             quote(state["target"]), "", "Selected payloads only. See [manifest.json](manifest.json).",
             "", quote(state["build"]), "", "## Static observations", ""]
    lines += [quote(x) for x in state["observations"]]
    for route, e in state["evidence"].items():
        lines += ["", f"[Complete REA record · {route}](engine-{route}/result.json)", "",
                  quote(f"{e['id']}  /  format {e['format']}  /  {e['operation']}")]
    if state.get("pseudocode"):
        lines += ["", "## Recovered pseudocode", "", quote(state["pseudocode"])]
    if state.get("findings"):
        lines += ["", "## Interpretation by the reviewer", ""]
        for f in state["findings"]:
            lines += [quote(f["text"]), quote("Sources  " + ", ".join(f["sources"])), ""]
    if state.get("summary"):
        lines += ["", "## ARTEX summary provided by the user · Unverified", "",
                  quote(state["summary"]["text"]), ""]
    lines += ["", "## Limits and next action", "",
              "The target was not executed. Static results alone cannot establish runtime behavior.", ""]
    lines += [quote(s) for s in state["blockers"] + state["pending"]]
    lines += ["", quote(state["next_action"]), "", "## Tools", "",
              quote(json.dumps(state["tools"], sort_keys=True)), "",
              "Recorded " + state["updated"] + ". Check the input before reusing this report.", ""]
    return "\n".join(lines)


def checkpoint(folder, state):
    state["updated"] = now()
    save(folder / "run.json", state)
    atomic(folder / "analysis.md", report(state))


def relevant(versions, route):
    keys = ["reapf"]
    if route in ("native", "javascript", "combined"):
        keys.append("rea")
    if route in ("native", "combined"):
        keys.extend(("ghidra", "jdk"))
    return {k: versions.get(k) for k in keys}


def start(out, info, question, versions):
    manifest = info.pop("manifest")
    folder = Path(tempfile.mkdtemp(prefix="case-" + now()[:10] + "-", dir=out))
    save(folder / "manifest.json", manifest)
    layers = sorted({p["layer"] for p in manifest["files"].values()})
    state = {**info, "schema": SCHEMA, "created": now(), "objective": question,
             "status": "in_progress", "tools": relevant(versions, info["route"]),
             "completed": ["manifest.json"], "pending": [], "blockers": [],
             "next_action": "Check whether the previous job is still running before continuing.",
             "observations": [f"{len(manifest['files'])} selected files across {', '.join(layers)}."],
             "findings": [], "evidence": {}}
    checkpoint(folder, state)
    return folder, state, manifest


def read_case(folder):
    folder = safe_dir(folder)
    state = read_json(folder / "run.json", 256 << 10)
    if state.get("schema") != SCHEMA:
        raise Problem("Older or unknown case format. Preserve it and recheck the original input in a new case.")
    manifest = read_json(folder / "manifest.json", 16 << 20)
    if fingerprint(manifest) != state["build"]:
        raise Problem("Saved manifest failed its fingerprint check.")
    records = state["evidence"]
    if not isinstance(records, dict) or set(records) - {"javascript", "native"}:
        raise Problem("Unknown evidence layout. Keep the historical case and recheck the input.")
    for route, e in records.items():
        raw = safe_dir(folder / ("engine-" + route)) / "result.json"
        if e["format"] != 2 or digest(raw) != e["sha256"]:
            raise Problem("Saved REA evidence changed or has an unsupported format. Recheck the input.")
        record = read_json(raw, 96 << 20)
        if (record.get("evidence_id") != e["id"] or record.get("evidence_format") != 2 or
                record.get("operation") != e["operation"] or record["subject"]["local_path"] != state["inputs"][route]):
            raise Problem("The saved observation belongs to a different case.")
    if state["status"] == "complete" and (set(state["inputs"]) & {"native", "javascript"}) != set(records):
        raise Problem("Complete case is missing its engine record.")
    if state.get("summary") and state["summary"]["build"] != state["build"]:
        raise Problem("The attached summary is for a different build.")
    return state, manifest


def validate(folder, item, config):
    state, original = read_case(folder)
    # Never use the path inside a saved case to select a new target.
    if item["resolved_path"] != state["target"]:
        raise Problem("Selected target differs from the original. Start a new case and compare the builds.")
    current = snapshot(item, state["route"], state["function"])
    reasons = []
    if current["build"] != state["build"] or current["inputs"] != state["inputs"]:
        reasons.append("Selected payloads changed")
    tools = inventory(config)
    versions = relevant(tools["versions"], state["route"])
    if versions != state["tools"] or any(tools["missing"][r] for r in state["evidence"]):
        reasons.append("Tool versions or availability changed")
    if reasons:
        return state, original, {"status": "recheck_required", "reasons": reasons,
                                 "changes": delta(original, current["manifest"])["changes"][:40],
                                 "next_action": "Keep this report as history. Start a new case on the verified build."}
    return state, original, None


def annotate(folder, state, manifest, data):
    if len(state["findings"]) >= 20:
        raise Problem("This case already has 20 interpretations.")
    text = plain(data.get("text"), 1600)
    sources = data.get("sources")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 12:
        raise Problem("Supply a list of 1 to 12 manifest path:line citations or the current evidence ID.")
    target = Path(state["target"])
    base = target if target.is_dir() else target.parent
    for ref in sources:
        ref = plain(ref, 512)
        if ref in (entry["id"] for entry in state["evidence"].values()):
            continue
        name, sep, number = ref.rpartition(":")
        if not sep or name not in manifest["files"] or not number.isdecimal() or not 1 <= int(number) <= 1000000:
            raise Problem("Unknown citation. Use a manifest path and a positive line number.")
        path = base / name
        if (path.resolve() != path or not path.is_relative_to(base) or path.stat().st_size > (8 << 20)
                or digest(path) != manifest["files"][name]["sha256"]):
            raise Problem("A cited source is missing, too large or has changed.")
        if len(path.read_text(encoding="utf-8").splitlines()) < int(number):
            raise Problem("Cited line is outside the file.")
    state["findings"].append({"text": text, "sources": sources, "date": now()})
    if state["route"] == "source" and not state["blockers"]:
        state.update(status="complete", pending=[], next_action="Review the cited interpretation with the user.")
    checkpoint(folder, state)


def compact(folder, state):
    keys = ("status", "objective", "target", "route", "build", "tools", "observations",
            "evidence", "pseudocode", "findings", "summary", "blockers", "pending", "next_action")
    return {"case": str(folder), "report": str(folder / "analysis.md"),
            **{k: state[k] for k in keys if k in state}}
