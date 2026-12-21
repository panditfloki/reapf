<p align="center"><picture>
  <source media="(max-width: 600px)" srcset="assets/cover-mobile.png">
  <img width="100%" src="assets/cover.png" alt="REAPF v4 agent skill by Pandit Floki for DYDXFX. Follow a click into the code, from an Export button to the CSV it returns.">
</picture></p>

**REAPF v4** is an agent skill for understanding software from the same chat you already use. Ask about a feature, see the files behind the answer and return to the same evidence after an update.

[Sample investigation](#follow-an-export) · [Tool selection](#choose-the-right-tool) · [What changes in v4](#from-v3-to-v4) · [Test results](#what-we-tested)

> **4.0.0** · Tested locally on Apple silicon with REA 7.2.0, Ghidra 12.2 and a full JDK 25. Examples use a synthetic app.

## Follow an export

Try the bundled synthetic example. The skill reads its own files and traces the export without opening a personal notes app.

```text
$reapf demo
```

<p align="center"><picture>
  <source media="(max-width: 600px)" srcset="assets/trace-mobile.png">
  <img width="100%" src="assets/trace.png" alt="Five steps from the Export click through the Electron bridge, request handler and CSV formatter, ending at line 3 of renderer.js.">
</picture></p>

**The code points to the screen.** We traced this route without running the app. A separate runtime check would be needed to confirm what happens during an actual export.

<details>
<summary><b>Check the five source references</b></summary>

| Step | Source | What the code shows |
| --- | --- | --- |
| 01 | `renderer.js` L1–2 | The button calls `window.notes.exportCsv` with one sample note. |
| 02 | `preload.cjs` L2–3 | The bridge sends the rows through `notes:export`. |
| 03 | `main.cjs` L3–4 | The handler passes the rows to `renderCsv`. |
| 04 | `csv.cjs` L2–3 | The formatter adds the header and quotes each field. |
| 05 | `renderer.js` L3 | The page assigns the returned text to `#output`. |

The expected text follows directly from those lines.

```csv
title,text
"First note","Hello"
```

</details>

### Ask the next question

- **Did the update change Export?** Build B added one comment in `csv.cjs`. The script changed, the main executable stayed identical and the same request reached the same handler.
- **Can I pick this up tomorrow?** REAPF reopened the saved case in a new process and checked both evidence IDs. A changed input or incompatible engine calls for a fresh check.

## Choose the right tool

<p align="center"><picture>
  <source media="(max-width: 600px)" srcset="assets/tools-mobile.png">
  <img width="100%" src="assets/tools.png" alt="REAPF identifies the feature, REA follows the request and Ghidra can inspect compiled code if needed. This sample ends in JavaScript.">
</picture></p>

| What you need | Where to start |
| --- | --- |
| Read compiled code, name functions or recover data types | [Ghidra](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build) provides the decompiler and an interactive workspace. |
| Inspect a package, trace Electron messages or query saved evidence | [REA](https://github.com/morluto/rea/releases/tag/rea-agents-7.2.0) exposes analysis tools to agents and command-line users. It can already use Ghidra. |
| Explain one feature across files and builds, then reopen the question | **REAPF v4** records selected payloads, checks citations and flags when a saved result needs review. |

### Install in a project

Use Python 3.9 or newer. From the package folder, choose the existing project where your agent should find the skill.

```sh
python3 -I -B install.py --project "/absolute/path/to/project"
```

The installer creates a project-local `.agents/skills/reapf` directory. Open that project in a client with local file and command access. Select **REAPF · Pandit Floki** if your client shows multiple copies.

The source package supports source review and case handling immediately. To bind existing engines during setup, supply `--node` for the executable and `--rea`, `--ghidra`, `--jdk` for the corresponding directories. Add `--require-engines` to require all four. The separate private Apple silicon kit includes its own runtimes. Keep its extracted folder in place. No project files are uploaded by the runner. The host chat has its own data policy.

### What belongs in one case?

The agent can save both a JavaScript observation and a named native function from one app. Each has an ID, provider and original payload. A manually redacted ARTEX summary can be attached as unverified text after the user confirms the build. There is no live ARTEX connection.

## From v3 to v4

| Earlier limitation | v4 behavior |
| --- | --- |
| A name lookup could drop vowel marks or pick a local file. | Preserve marks, separate names from explicit paths and confirm approximate matches. |
| Tool locations were fixed to one computer. | Bind local paths at setup and check the requested provider. |
| A report could lose its connection to the code. | Retain full observations and check cited line numbers against the selected source files. |
| An identical executable could hide changed scripts. | Compare the selected layers and identify the files that changed. |
| Reopening a case depended on the agent reading notes. | Verify the manifest, engine versions and saved records before reuse. |

## What we tested

On one synthetic app, the JavaScript path displayed CSV on screen. The independent ARM64 function returned −1 on negative input and otherwise added two amounts in paise, according to its recovered pseudocode. No runtime behavior was measured. There is no claim of a speed or accuracy advantage over the underlying engines.

<details>
<summary><b>Compatibility and checks</b></summary>

The [REA 7.2.0 bridge requirements](https://github.com/morluto/rea/blob/rea-agents-7.2.0/docs/getting-started/installation.md#ghidra) cover the supported JDK and backend. The local test used Node 24.22.1, [Ghidra 12.2](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build) and Temurin 25.0.5.1. A CLI check and an isolated local MCP check returned the same JavaScript evidence ID. The skill uses the CLI. It does not register a server.

A clean process reopened both format 2 records. The test rejected modified evidence and a note for the wrong build. Earlier reports remain readable as history. Recheck the original input when an older record cannot be validated.

Run `python3 -I -B tests/test_package.py` from the source folder for the portable checks. The package supports partial work when a provider is missing. The browser walkthrough only displays recorded samples.

</details>

Use only applications and files you are authorized to inspect.

---

Created by **Pandit Floki** · © 2026 dydxfx · [dydxfx.com](https://dydxfx.com) · All rights reserved.
