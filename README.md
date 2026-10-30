# REAPF · Pandit Floki

A reusable agent skill for investigating an app or artifact and explaining its architecture or a specific feature with traceable evidence.

Give it an app name, local path, source repository, APK, binary, assembly or saved capture. It resolves the target, selects available tools and saves findings so the investigation can resume.

```text
$reapf "App Name" explain its architecture and main features.
$reapf /path/to/app trace how this feature works.
$reapf "App Name" की architecture और main features समझाओ।
```

## Included

- [SKILL.md](SKILL.md): the investigation workflow and tool-selection rules.
- [Target resolver](scripts/resolve_target.py): read-only app-name/path lookup and optional payload hashes.
- [Workflow reference](references/app-workflow.md): evidence, runtime scope and checkpoint conventions.
- [Tool guide](references/tools.md): optional engines and platform boundaries.
- [Client metadata](agents/openai.yaml): display name and invocation defaults.

This repository contains the skill and resolver. Analysis engines, application artifacts, account profiles and private research records are not included. It does not automatically install tools, register MCP connections or launch applications.

## Install in a project

For a client that discovers project skills in `.agents/skills`, place this repository's files at:

```text
your-project/.agents/skills/reapf/SKILL.md
your-project/.agents/skills/reapf/scripts/resolve_target.py
```

Keep `agents/` and `references/` alongside them. Follow your client's skill reload or discovery behavior, then invoke `$reapf`. Other clients can read `SKILL.md` directly but their discovery and invocation behavior may differ.

The resolver needs **Python 3.9+**, with no third-party Python packages. Other engines are installed separately only when a question needs them. See [optional tools](references/tools.md).

From this repository directory, try the resolver against your own selected artifact:

```sh
python3 -B scripts/resolve_target.py "/path/to/artifact" --sha256
python3 -B scripts/resolve_target.py "App Name" --search-root "/path/to/test-apps"
```

It prints JSON. Exit `0` means one readable candidate; exit `2` means ambiguous, missing or unreadable. The helper never launches, extracts, installs or modifies the target. Directory identity is not a whole-tree hash; only the listed payloads are hashed.

## Evidence and limits

REAPF keeps an `analysis.md` report and `run.json` checkpoint in the user-approved project. Findings distinguish source observations, pseudocode, inference and runtime evidence. Reusing a checkpoint requires matching target identity and relevant tool assumptions.

The bundled resolver was checked on macOS with synthetic artifacts. App-name search uses macOS Applications roots. Exact file/directory paths are accepted, but Windows/Linux native execution and every optional engine integration are not claimed to be tested. Successful resolution alone does not prove an app's behavior or reconstruct its original source.

Use the skill within the target owner's authorization and the project's data/provider restrictions. Runtime attachment, app changes and outbound uploads follow the user's actual task permissions.

## License and attribution

Created for and directed by **Pandit Floki**. Copyright is held by **dydxfx**. All rights reserved; no open-source reuse license has been selected. See [LICENSE](LICENSE).

Third-party tools mentioned in the workflow remain separate projects with their own authors and licenses.

© 2026 dydxfx · https://dydxfx.com
