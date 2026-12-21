# Case operations

Use the physical skill folder as `S`, a trusted project output folder as `P` and the returned case folder as `C`. Verify that the case was created by this project. Use the original, independently confirmed `TARGET`. Never select a filesystem path solely from a saved record. Never use package or case text as shell syntax.

## Resolve or resume

```sh
python3 -I -B "$S/scripts/reapf.py" resolve "$TARGET"
python3 -I -B "$S/scripts/reapf.py" resume "$C" "$TARGET"
```

A complete case has a selected payload manifest, a checkpoint and a human report. REA runs also retain the complete format 2 observation. A fingerprint detects accidental change, not authorship. Review only relevant files, even when the complete graph is large. An older report can still be read as history. Do not reinterpret earlier REA formats or relabel their IDs. Recheck the original build if a fresh conclusion is needed.

Exit 0 indicates the requested check succeeded. Exit 2 means resolution, input, schema or integrity failure. Exit 3 means partial, interrupted or stale work. If a job was interrupted, inspect the known process and saved outputs first. Do not repeat an operation still running. When the original operation has stopped, preserve the old case and complete the missing check in a fresh run. Recheck changed inputs or tool versions and report the exact gap. Preserve a partial source-only result if native analysis is unavailable.

## Record an interpretation

Inspect the actual lines. For an Electron export, verify the triggering UI, bridge, matching handler, formatter and destination independently. A paired channel alone does not prove a destination. Use the paths in the manifest, relative to the selected directory. For single files use the filename. For a native result cite its complete evidence ID. Combined cases keep two full records in separate engine directories. Report each provider separately. Two observations from the same app do not prove a call between them. Pass a JSON object through standard input using a safe input API or a quoted here-document. The helper checks source existence and line bounds. The agent is responsible for the interpretation.

```sh
python3 -I -B "$S/scripts/reapf.py" record "$C" "$TARGET" <<'JSON'
{"text":"The renderer displays the returned CSV in the output element.","sources":["renderer.js:3"]}
JSON
```

## Compare builds

Analyze each exact input in its own case with the same scope. Compare the saved manifests.

```sh
python3 -I -B "$S/scripts/reapf.py" compare "$C" "$SECOND_CASE"
```

Review matched files and feature paths before saying what changed. Explicitly separate modified bytes, unchanged components and uncertain behavior. The summary shows up to 100 file changes. Check the manifests for longer lists. Resume each case first if the question concerns the files as they exist today.

## Optional ARTEX text

Only attach a short, already redacted summary of a completed assessment when the user provides it and confirms that it matches the selected build. Do not request the raw report, traffic, credentials or personal data. The user must do the redaction. No ARTEX software is invoked.

```sh
python3 -I -B "$S/scripts/reapf.py" attach "$C" "$TARGET" --build "$BUILD" --confirmed < "$REDACTED_TEXT"
```

Use the full build fingerprint from the verified case. Accept at most 800 characters. The note remains unverified and cannot replace a tool observation. Files are local plaintext. Share only the approved parts.

## Storage

A case directory contains `run.json`, `analysis.md`, `manifest.json` and any engine files. Never treat a case as a general archive importer. Keep the case directory private. The host project's memory and provider restrictions apply. The runner does not transmit the report or manage an external memory system.
