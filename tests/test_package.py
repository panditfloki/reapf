"""Exercise the installed package with temporary local samples. No network or account is used."""
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Cases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(os.environ.get("TMPDIR", ".")))
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.project = self.work / "Sample project"
        self.project.mkdir()
        self.install = [ROOT / "install.py", "--project", self.project]
        self.run_cli(*self.install)
        self.skill = self.project / ".agents/skills/reapf"
        self.out = self.project / "cases"
        self.src = self.work / "Notes"
        self.src.mkdir()
        (self.src / "main.js").write_text("const text = 'Example';\nconsole.log(text);\n")
        self.apps = self.work / "Apps"
        self.apps.mkdir()

    def run_cli(self, *args, code=0, text=""):
        run = subprocess.run([sys.executable, "-I", "-B", *args], input=text, timeout=45,
                             text=True, capture_output=True, cwd=self.work)
        self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
        if run.stdout:
            return json.loads(run.stdout)
        self.assertFalse("Traceback" in run.stderr)

    def call(self, *args, **kwargs):
        return self.run_cli(self.skill / "scripts/reapf.py", *args, **kwargs)

    def app(self, name, root=None):
        path = (root or self.apps) / (name + ".app") / "Contents"
        path.mkdir(parents=True)
        (path / "Info.plist").write_bytes(plistlib.dumps({"CFBundleName": name}))
        return path.parent

    def lookup(self, name, code=0):
        return self.call("resolve", name, "--search-root", self.apps, code=code)

    def case(self):
        result = self.call("analyze", self.src, "--out", self.out, code=3)
        self.assertEqual(result["route"], "source")
        return Path(result["case"])

    def test_installer_repeat_and_preserve(self):
        self.assertEqual(self.run_cli(*self.install)["status"], "unchanged")
        (self.skill / "SKILL.md").write_text("User edit")
        self.run_cli(*self.install, code=2)
        info = self.run_cli(*self.install, "--replace")
        self.assertEqual((Path(info["backup"]) / "SKILL.md").read_text(), "User edit")

    def test_linked_destination(self):
        (self.src / ".agents").symlink_to(self.project)
        self.run_cli(ROOT / "install.py", "--project", self.src, code=2)
        self.assertFalse((self.project / "skills").exists())

    def test_bare_name_vs_file(self):
        (self.work / "Inbox").write_text("unrelated")
        app = self.app("Inbox")
        self.assertEqual(self.lookup("Inbox")["candidates"][0]["resolved_path"], str(app))
        self.assertEqual(self.lookup("./Inbox")["candidates"][0]["kind"], "file")

    def test_unicode_marks_and_canonical_match(self):
        self.app("\u092e\u092f")
        self.assertEqual(self.lookup("\u092e\u093e\u092f\u093e", 2)["status"], "not_found")
        self.app("Cafe\u0301")
        self.assertEqual(self.lookup("CAF\u00c9")["status"], "resolved")

    def test_single_partial_and_duplicate(self):
        self.app("Notes Pro")
        self.assertEqual(self.lookup("Notes", 2)["status"], "ambiguous")
        self.app("Notes Pro", self.apps / "Subfolder")
        self.assertEqual(len(self.lookup("Notes Pro", 2)["candidates"]), 2)

    def test_links_and_metadata(self):
        p = self.app("Example") / "Contents/Info.plist"
        p.rename(self.work / "external")
        p.symlink_to(self.work / "external")
        self.assertEqual(self.lookup("Example", 2)["status"], "unreadable")
        (self.src / "data").symlink_to(self.work / "external")
        self.call("analyze", self.src, "--out", self.out, code=2)
        self.assertFalse(self.out.exists())

    def test_output_boundary(self):
        self.call("analyze", self.src, "--out", self.src / "generated", code=2)
        self.out.symlink_to(self.src)
        self.call("analyze", self.src, "--out", self.out, code=2)
        self.assertEqual([x.name for x in self.src.iterdir()], ["main.js"])

    def test_citations_and_reopen(self):
        c = self.case()
        for source in ("main.js:0", "missing.js:1", "main.js:3", "../main.js:1"):
            self.call("record", c, self.src, code=2, text=json.dumps({"text": "Check", "sources": [source]}))
        item = {"text": "Logs a message", "sources": ["main.js:2"]}
        self.call("record", c, self.src, text=json.dumps(item))
        self.assertEqual(self.call("resume", c, self.src)["findings"][0]["sources"], item["sources"])
        self.assertIn(item["text"], (c / "analysis.md").read_text())

    def test_build_and_diff(self):
        c = self.case()
        old = (c / "run.json").read_bytes()
        (self.src / "main.js").write_text("const text = 'B';\n")
        stale = self.call("resume", c, self.src, code=3)
        self.assertEqual(stale["status"], "recheck_required")
        self.assertNotIn("findings", stale)
        self.assertEqual((c / "run.json").read_bytes(), old)
        comp = self.call("compare", c, self.case())
        self.assertEqual(comp["changes"], [{"file": "main.js", "layer": "source", "change": "modified"}])

    def test_manual_note(self):
        c = self.case()
        key = json.loads((c / "run.json").read_text())["build"]
        for build, note, flags in [(key, "Test", []), ("wrong", "Test", ["--confirmed"]),
                                  (key, "\u202e", ["--confirmed"]), (key, "a"*801, ["--confirmed"])]:
            self.call("attach", c, self.src, "--build", build, *flags, text=note, code=2)
        note = "<strong>External</strong>\n\n# Header"
        x = self.call("attach", c, self.src, "--build", key, "--confirmed", text=note, code=3)
        self.assertIs(x["summary"]["verified"], False)
        self.assertIn("\n    # Header", (c / "analysis.md").read_text())
        self.call("attach", c, self.src, "--build", key, "--confirmed", text="replace", code=2)
        self.assertNotIn("summary", self.call("resume", self.case(), self.src, code=3))

    def test_old_record_wrong_target_and_mutated_manifest(self):
        c = self.case()
        self.call("resume", c, self.apps, code=2)
        (c / "manifest.json").write_text("{}")
        self.call("resume", c, self.src, code=2)
        (c / "run.json").write_text('{"status":"complete"}')
        self.assertIn("Older", self.call("resume", c, self.src, code=2)["message"])

    def test_demo_stays_in_skill(self):
        (self.skill / "local.json").write_text("{}")
        self.app("Notes")
        info = self.call("demo", "--out", self.out, code=3)
        self.assertEqual(info["target"], str(self.skill / "examples/notes"))
        self.assertEqual(info["route"], "javascript")
        self.assertEqual(len(json.loads((Path(info["case"]) / "manifest.json").read_text())["files"]), 6)

    def test_tool_missing_and_version_change(self):
        (self.skill / "local.json").write_text("{}")
        info = self.call("analyze", self.src, "--kind", "javascript", "--out", self.out, code=3)
        self.assertTrue(info["blockers"])
        c = Path(info["case"])
        self.assertFalse((c / "engine-javascript").exists())
        data = json.loads((c / "run.json").read_text())
        data["tools"]["rea"] = "6.8.0"
        (c / "run.json").write_text(json.dumps(data))
        self.assertEqual(self.call("resume", c, self.src, code=3)["status"], "recheck_required")


if __name__ == "__main__":
    unittest.main(verbosity=2)
