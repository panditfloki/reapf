"""Small read-only REA adapter. Tool locations come only from the installed skill."""
from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
VERSION = "4.0.0"
REA = "7.2.0"


class Problem(Exception):
    pass


def read_json(path, maximum=4 << 20):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise Problem(f"Expected a regular JSON file under {maximum} bytes: {path.name}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise Problem(f"Invalid object in {path.name}")
    return data


def safe_dir(p, *, create=False):
    p = Path(os.path.abspath(Path(p).expanduser()))
    if p.resolve() != p or p.is_symlink():
        raise Problem(f"Select a physical directory without symlink parents: {p}")
    if create:
        p.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not p.is_dir():
        raise Problem(f"Directory unavailable: {p}")
    return p


def configuration():
    f = HERE / "local.json"
    return read_json(f, 16384) if f.exists() else {}


def toolkit_config(toolkit):
    """The optional local toolkit layout. Paths never come from a target or a saved case."""
    r = Path(toolkit).resolve(strict=True) / "runtimes"
    v = r / "reapf-v4"
    jdks = sorted((v / "jdk").glob("*/Contents/Home"))
    paths = {"node": r / "node-rea/bin/node",
             "rea": v / "rea/node_modules/rea-agents",
             "ghidra": r / "ghidra-12/ghidra_12.2_PUBLIC"}
    if len(jdks) == 1:
        paths["jdk"] = jdks[0]
    return {k: str(p.resolve()) for k, p in paths.items()}


def properties(file):
    if not file.is_file():
        return {}
    return {k.strip(): v.strip().strip('"') for line in file.read_text().splitlines()
            if "=" in line for k, v in [line.split("=", 1)]}


def inventory(config):
    missing = {"javascript": [], "native": []}
    versions = {"reapf": VERSION}
    if not config.get("node") or not os.access(config["node"], os.X_OK) or not Path(config["node"]).is_file():
        missing["javascript"].append("Node executable unavailable")
    rea = Path(config["rea"]) if config.get("rea") else None
    if rea and (rea / "scripts/rea.mjs").is_file() and (rea / "package.json").is_file():
        pkg = read_json(rea / "package.json")
        versions["rea"] = pkg.get("version")
        if pkg.get("name") != "rea-agents" or versions["rea"] != REA:
            missing["javascript"].append(f"Requires rea-agents {REA} for Evidence format 2")
    else:
        missing["javascript"].append("REA package unavailable")
    missing["native"].extend(missing["javascript"])
    gh = Path(config["ghidra"]) if config.get("ghidra") else None
    jdk = Path(config["jdk"]) if config.get("jdk") else None
    if gh:
        versions["ghidra"] = properties(gh / "Ghidra/application.properties").get("application.version")
    if not gh or versions.get("ghidra") != "12.2" or not (gh / "support/analyzeHeadless").is_file():
        missing["native"].append("Ghidra 12.2 installation unavailable")
    if jdk:
        versions["jdk"] = properties(jdk / "release").get("JAVA_VERSION", "")
    major = (versions.get("jdk") or "").split(".")[0]
    if not jdk or not major.isdecimal() or int(major) < 25 or not all(
            os.access(jdk / "bin" / x, os.X_OK) for x in ("java", "javac")):
        missing["native"].append("Full JDK 25 or newer unavailable")
    if os.name != "posix":
        for route in missing:
            missing[route].append("This local adapter requires a POSIX host")
    return {"versions": versions, "missing": missing, "source": "available",
            "artex": "manual redacted summary only"}


def environment(config, work, native, cache):
    env = {"LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8", "NO_COLOR": "1",
           "PATH": str(Path(config["node"]).parent) + os.pathsep + "/usr/bin:/bin:/usr/sbin:/sbin",
           "PYTHONDONTWRITEBYTECODE": "1"}
    for key in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "XDG_CONFIG_HOME"):
        env[key] = str(safe_dir(work / key.lower(), create=True))
    for key in ("CLANG_MODULE_CACHE_PATH", "REA_DARWIN_MODULE_CACHE_PATH"):
        env[key] = str(safe_dir(cache / key.lower(), create=True))
    if native:
        java = config["jdk"]
        env.update(JAVA_HOME=java, GHIDRA_INSTALL_DIR=config["ghidra"], REA_ANALYSIS_PROVIDER="ghidra",
                   JAVA_TOOL_OPTIONS=f'-XX:-UsePerfData "-Duser.home={env["HOME"]}" "-Djava.io.tmpdir={env["TMPDIR"]}"')
        env["PATH"] = str(Path(java) / "bin") + os.pathsep + env["PATH"]
        if sys.platform == "darwin":
            developer = Path("/Library/Developer/CommandLineTools")
            if (developer / "usr/bin/swiftc").is_file():
                env["REA_DARWIN_SWIFTC_PATH"] = str(developer / "usr/bin/swiftc")
                env["SDKROOT"] = str(developer / "SDKs/MacOSX.sdk")
    return env


def invoke(config, args, work, *, cache, native=False, timeout=150):
    """Use an isolated process group and files inside the selected run."""
    env = environment(config, work, native, cache)
    cmd = [config["node"], str(Path(config["rea"]) / "scripts/rea.mjs"), *args]
    out, err = work / "result.json", work / "stderr.log"
    with out.open("xb") as stdout, err.open("xb") as stderr:
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise Problem("Engine interrupted or timed out. Inspect local logs before retrying.") from exc
    if proc.returncode:
        raise Problem(f"REA exited {proc.returncode}. Check {work.name}/stderr.log and {work.name}/result.json locally.")
    return out


def doctor(config, work):
    status = inventory(config)
    checks = status["checks"] = {}
    if status["missing"]["javascript"]:
        return status
    with tempfile.TemporaryDirectory(dir=work, prefix="check-") as tmp:
        base = Path(tmp)
        for route in ("javascript", "native"):
            if status["missing"][route]:
                continue
            try:
                native = route == "native"
                args = ["doctor", "--provider", "ghidra", "--json"] if native else ["--version"]
                out = invoke(config, args, safe_dir(base / route, create=True), cache=work / ".reapf-cache", native=native, timeout=70)
                if native:
                    result = read_json(out)
                    checks["provider"] = {i["name"]: i["ok"] for i in result["scope_checks"]}
                    if not result["healthy"] or not checks["provider"].get("ghidra-java"):
                        raise Problem("Ghidra provider checks failed")
                elif out.read_text().strip() != REA:
                    raise Problem("Unexpected REA version")
                checks[route] = "provider ready" if native else "CLI available"
            except (Problem, OSError, ValueError, KeyError) as exc:
                checks[route] = str(exc).split(". Check ")[0]
                status["missing"][route].append(checks[route])
    return status


def analyze(config, route, path, function, work, digest, cache):
    native = route == "native"
    args = (["decompile", str(path), "--procedure=" + function] if native else
            ["analyze-javascript-application", str(path)])
    out = invoke(config, args + ["--detail", "complete", "--json"], work, cache=cache, native=native)
    record = read_json(out, 96 << 20)
    expected = "procedure_pseudo_code" if native else "analyze_javascript_application"
    if (record.get("operation") != expected or record.get("evidence_format") != 2
            or not isinstance(record.get("evidence_id"), str) or not record["evidence_id"].startswith("ev_")
            or record.get("subject", {}).get("local_path") != str(path)):
        raise Problem("Unexpected REA identity or operation. Keep this record for review only.")
    if native:
        if (record["provider"]["id"] != "ghidra" or record["provider"]["version"] != "12.2"
                or record["subject"]["identity"]["sha256"] != digest
                or not isinstance(record["normalized_result"], str) or not record["normalized_result"].strip()):
            raise Problem("Native result did not match the selected payload or provider")
    elif record["provider"]["id"] != "rea-javascript-application":
        raise Problem("Unexpected JavaScript provider")
    return record
