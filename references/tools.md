# Optional analysis tools

Only the Python resolver is bundled. It uses Python 3.9 or later and the standard library. App-name discovery is designed for macOS; local files and directories can be inspected by path. Native Windows/Linux runtime acceptance is not established by the macOS checks.

The agent selects tools already installed or connected. No single analysis engine is mandatory for every target.

| Component | Use |
| --- | --- |
| REA / reverse-engineer-anything | Connected native, managed or JavaScript analysis, depending on available operations |
| Ghidra | Native static analysis and pseudocode |
| radare2 / Rizin / ImHex | Focused binary, disassembly or format inspection |
| JADX / Apktool | Android code versus resources/manifest |
| ILSpy / dnSpyEx | Managed .NET code; debugger platform requirements vary |
| Frida | Selected process/device instrumentation |
| mitmproxy | Authorized runtime HTTP observation |
| angr | Bounded symbolic execution with explicit assumptions |
| LeanToken / SmokingGun / Flameox | Optional source retrieval, static complexity candidates and profiling |

These projects retain their own authors, licenses and installation requirements. Their binaries, source, datasets and licenses are not bundled or relicensed here. Install only from the chosen project's authoritative distribution when the user has authorized that installation.

Check the selected engine's supported backend versions rather than assuming the newest release is compatible. Record the actual versions in each analysis. CLI availability, MCP connection, successful analysis and platform/device acceptance are separate observations.

Licensed tools, paid APIs, credentials and external services are optional and require their own access. REAPF supplies no license or account access.
