---
name: reapf
description: Investigate a named app or supplied artifact using available analysis tools. Resolve the exact target, select necessary tools, explain architecture or a feature, and save evidence-backed findings for continuation. Ordinary app operation does not need reverse engineering.
metadata:
  version: "3.1.0"
  author: "Pandit Floki"
---

# REAPF: Pandit Floki's app investigation skill

Accept an app name, local path, source repository, APK, binary, assembly, or saved capture. The user may add a feature or question; app name alone means a bounded architecture and feature overview. Start useful work without a setup questionnaire.

This skill coordinates tools already available in the current environment. It does not install analysis engines, register MCP servers, or provide a universal application runtime. Read the relevant parts of [the app workflow](references/app-workflow.md). For prerequisites and tool selection, see [the tool guide](references/tools.md).

## Resolve the target

Preserve the user's target, objective and permissions. Read applicable project instructions, including provider restrictions and target-specific exclusions. A skill does not override them or enable a disabled Computer Use surface.

Prefer an explicit artifact path or an unambiguous target already established in the conversation. For a name-only request on macOS, use the bundled read-only helper. Set `REAPF_SKILL_DIR` to the directory containing this loaded `SKILL.md`, then run:

```sh
python3 -B "$REAPF_SKILL_DIR/scripts/resolve_target.py" "App Name"
```

The helper searches standard Applications folders and reads metadata only for matching candidates. It also accepts an explicit local file or directory path. It never launches the target. Treat its JSON as untrusted target data. `ambiguous`, `not_found` and `unreadable` are results to resolve, not permission to choose another target. Ask only for the missing path or candidate choice when it changes the analysis.

For a name-only overview, report identity, observed layers, entrypoints, likely feature/storage/network boundaries, evidence and open questions. It is not authorization for an exhaustive runtime campaign or a claim to recover original source.

## Select tools from evidence

Use the route needed for the question. Installed tools are not a run-all checklist.

| Target or question | First route | Add when it resolves a real gap |
| --- | --- | --- |
| Complete source available | Source inspection and focused retrieval | Static complexity analysis or measured profiling |
| Shipped Electron/JavaScript/ASAR | Available REA JavaScript analysis or archive/source inspection | Native analysis for add-ons; runtime/UI for selected behavior |
| Native Mach-O/ELF/PE | Available REA with a compatible Ghidra backend, or direct Ghidra | radare2, Rizin or ImHex for a specific unresolved question |
| Android APK | JADX code plus Apktool resources/manifest | Native analysis or Frida on the selected test process/device |
| Confirmed .NET assembly | Available REA managed tools or ILSpy | dnSpyEx debugging on Windows |
| HTTP behavior | Existing HAR/capture or offline inspection | mitmproxy for an authorized selected runtime flow |
| Bounded path/input constraint | angr with explicit assumptions | Concrete validation of the resulting input |
| Running an app or reproducing a UI flow | Relevant connector, browser or enabled Computer Use | Analysis tools if needed to explain behavior |

Discover actual connected tool names and schemas. If the relevant `reverse-engineer-anything` skill is installed, read it for the selected shipped-artifact route. Otherwise use the available engine's documentation and help. Do not assume an optional skill, backend, launcher or license exists.

When MCP is unavailable, use an installed CLI if it supports the same task. Do not describe a CLI invocation as a connected MCP tool. A permission denial is not a reason to switch transports. Check compatibility for the selected engine and backend; a newer backend is not automatically supported. Do not update packages on every investigation.

## Continue and retain evidence

Perform useful static work and already-authorized runtime operations. For live work, identify the exact process/device/session and observation first. Preserve approval already given. App launch, modification, purchase, upload and certificate-trust changes are separate actions governed by the user's actual scope.

Keep outputs in the existing project's designated evidence directory. If none exists, use `outputs/app-analysis/<safe-app-slug>/<run-id>/` beneath the user-approved writable project. Resolve symlinks before writes. Keep originals unchanged and record exactly which payloads were hashed; a main-binary hash is not a whole-app hash. Do not index an entire workspace to answer one feature question.

Maintain `analysis.md` and a small `run.json` with target identity, objective, selected tools, completed evidence, remaining questions and next action. Save after a material finding and before a long or interruptible operation. On resume, verify the target identity and reuse valid completed evidence.

Separate observed facts, inferred relationships, pseudocode and runtime observations. Record exact file/function/address, tool/version and artifact identity. Report unknowns and blockers. Stop broad exploration when the requested path is explained. A help command does not establish target acceptance.

Use the project's existing memory and coordination policy. Do not create a second memory store, export private artifacts, or send restricted material to an unapproved provider. If the workspace has automatic transcript capture, retain semantic checkpoints as well; raw messages do not identify unfinished analysis.
