# Selecting local tools

| Input | First useful check | Limits |
| --- | --- | --- |
| Complete source | Read the relevant entry point, dependencies and callers. Save a scoped manifest and cited interpretation. | Builds and package scripts are unnecessary. |
| Packaged JavaScript or Electron | REA 7.2 reads the supplied JavaScript tree or ASAR. Check graph coverage, channel observations, handlers and the data destination. | Some calls are dynamic. A parse failure requires an explicit gap. |
| Native Mach-O, PE or ELF | Choose the one relevant known function and use the REA Ghidra provider. | Pseudocode is recovered text. Names and types may be estimates. |
| Android, managed code, other containers | Inventory the supplied file. Use available, authorized static readers such as JADX, Apktool or ILSpy for the relevant component. | These are agent choices outside the bundled adapter. Check actual availability. |
| Existing report | Keep a redacted summary provided by the user separate from tool observations. | No automated assessment, remote endpoint or raw report import. |

For a bundled app, the manifest covers metadata, the selected main executable and packaged JS when available. It never represents all resources, extensions and helpers. For source choose a small directory. The manifest lists exclusions. Select a narrower path if a symlink, special file, 20,000-file limit or 2 GiB size limit prevents a stable inventory. Compare the same scope across versions.

The local installer records the trusted runtime paths beside this skill in `local.json`. To verify an installation or diagnose a missing engine, run the scoped check.

```sh
python3 -I -B "$S/scripts/reapf.py" doctor --work "$P"
```

The managed adapter uses the REA 7.2.0 CLI, a compatible Node runtime, Ghidra 12.2 and a full JDK 25 or newer. The local setup has been exercised on Apple silicon. Do not claim other combinations have been validated. The CLI saves complete Evidence locally and does not register a server. If real MCP tools already exist, use only the tools and input schemas the client exposes. Respect permission denials across all transports. Do not auto-upgrade or run every installed tool.

If the optional local engines are absent, source and manifest work remain available. For a native blocker, report exactly which prerequisite is absent. Keep existing evidence and avoid repeating an unchanged failing call.
