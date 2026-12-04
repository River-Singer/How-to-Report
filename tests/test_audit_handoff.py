"""Synthetic declarations exercising the optional two-stage Audit Run handoff."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "audit-handoff"
SCHEMA = "htr.audit-handoff/1"


def store(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AuditHandoffTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="audit-handoff-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.package = self.root / "standalone"
        self.scripts = self.package / "scripts"
        self.scripts.mkdir(parents=True)
        for name in ("validate_run", "discovery_graph", "write_boundary", "audit_handoff"):
            shutil.copy(SOURCE / "shared" / "scripts" / (name + ".py"), self.scripts)
        shutil.copy(SOURCE / "report-audit" / "scripts" / "audit_run.py", self.scripts)
        shutil.copytree(SOURCE / "report-audit" / "assets", self.package / "assets")
        self.ledger = self.root / "ledger-1.md"
        shutil.copyfile(FIXTURE / "ledger-1.md", self.ledger)

    def cli(self, *args, script="audit_handoff", code=0):
        result = subprocess.run([sys.executable, "-I", str(self.scripts / (script + ".py")),
                                 *map(str, args)], cwd=self.root, capture_output=True,
                                text=True, encoding="utf-8")
        self.assertEqual(code, result.returncode, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def prepare(self, revision, previous=None):
        paths = {key: self.root / f"{key}-{revision}.{suffix}" for key, suffix in
                 [("brief", "json"), ("report", "md"), ("plan", "json"), ("first", "json"),
                  ("return", "json"), ("note", "md")]}
        paths["audit"] = self.root / f"audit-{revision}"
        paths["findings"] = paths["audit"] / "findings.json"
        initial = revision == 1
        shutil.copyfile(FIXTURE / f"report-{revision}.md", paths["report"])
        if initial:
            shutil.copyfile(FIXTURE / "brief-1.json", paths["brief"])
        else:
            store(paths["brief"], {**load(FIXTURE / "brief-1.json"), "items": []})
        history = ["--previous", previous] if previous else []
        self.cli("plan", paths["brief"], "--target", paths["report"], "--target-revision",
                 revision, *history, "--output", paths["plan"])
        self.cli("init", paths["audit"], "--target", paths["report"], "--target-revision",
                 revision, "--run-id", f"review-{revision}", script="audit_run")
        note = "工程夹具中的回述：" + paths["report"].read_text(encoding="utf-8")
        paths["note"].write_text(note, encoding="utf-8")
        self.cli("first-read", paths["audit"], "--note", paths["note"], "--exposure",
                 "unknown" if initial else "recheck", "--output", paths["first"])
        return paths

    def record(self, paths, revision, statuses):
        run = load(paths["audit"] / "run.json")
        run["sources"] = [run["sources"][0], {"id": "ledger", "revision": 1,
                          "ref": self.ledger.as_posix(), "content_hash": sha(self.ledger)}]
        run["checks"] = [run["checks"][0]]
        findings = {"schema": SCHEMA, "kind": "findings", "plan_sha256": sha(paths["plan"]),
                    "first_read_sha256": sha(paths["first"]), "items": []}
        for identity, status in statuses.items():
            if identity == "sample":
                scope, source = "第1页图注", "抽查行"
                observed = "图注18/100，台账18/20" if status == "fail" else "图注与台账均为抽查20件中18件通过"
                action = "按抽查20件说明分母"
            else:
                scope, source = "第1页标题", "审批状态行"
                observed = "标题写作完成，材料是待批" if status == "fail" else "标题保留待批准"
                action = "将标题改为全量推广待批"
            run["checks"].append({"id": identity, "target": {"id": "audit-target", "revision": revision},
                                  "scope": scope, "method": "对照指定台账行", "status": status,
                                  "detail_ref": "findings.json"})
            findings["items"].append({"id": identity, "evidence": [{"id": "ledger", "revision": 1,
                                                                    "locator": source}],
                                      "observation": observed, "action": action if status != "pass" else ""})
        store(paths["findings"], findings)
        store(paths["audit"] / "run.json", run)

    def check(self, paths, *args, code=0):
        return self.cli("check", paths["audit"], "--plan", paths["plan"], "--first-read",
                        paths["first"], "--findings", paths["findings"], *args, code=code)

    def test_repaired_figure_and_unplanned_title_follow_same_locations(self):
        old = self.prepare(1)
        self.record(old, 1, {"sample": "fail", "rollout": "fail"})
        self.check(old, "--output", old["return"])
        first = self.cli("verify", old["return"])
        self.assertEqual(first["independence"], "not_verified_by_command")
        self.assertEqual(first["items"][1]["origin"], "auditor")
        self.assertEqual(first["items"][0]["evidence"][0]["sha256"], sha(self.ledger))
        new = self.prepare(2, old["return"])
        planned = load(new["plan"])
        self.assertEqual(planned["previous"]["sha256"], sha(old["return"]))
        self.assertEqual([row["previous_locator"] for row in planned["items"]],
                         ["第1页图注", "第1页标题"])
        self.assertEqual(planned["items"][1]["previous_origin"], "auditor")
        self.record(new, 2, {"sample": "pass"})
        checked = self.check(new)
        self.assertEqual([row["status"] for row in checked["items"]], ["pass", "not_run"])
        self.assertEqual(checked["target"]["revision"], 2)
        self.assertEqual(checked["target"]["sha256"], sha(new["report"]))
        self.assertEqual(checked["exposure"], "recheck")
        self.record(new, 2, {"sample": "pass", "rollout": "pass"})
        self.check(new, "--output", new["return"])
        final = self.cli("verify", new["return"])
        self.assertEqual([(row["status"], row["locator"]) for row in final["items"]],
                         [("pass", "第1页图注"), ("pass", "第1页标题")])
        self.assertEqual(self.cli("verify", old["return"]), first)

    def test_no_passing_result_survives_changed_inputs_or_substituted_return(self):
        paths = self.prepare(1)
        self.record(paths, 1, {"sample": "pass"})
        self.check(paths, "--output", paths["return"])
        for key in ("brief", "report", "plan", "note", "findings", "first", "ledger"):
            path = self.ledger if key == "ledger" else paths[key]
            with self.subTest(key=key):
                before = path.read_bytes()
                path.write_bytes(before + b" ")
                verdict = self.cli("verify", paths["return"], code=1)
                self.assertFalse(verdict["valid"])
                self.assertNotIn("items", verdict)
                path.write_bytes(before)
        changed = load(paths["return"])
        changed["items"] = []
        store(paths["return"], changed)
        self.assertIn("differs from current", self.cli("verify", paths["return"], code=1)["error"])

    def test_wrong_source_revision_and_wrong_target_position_fail(self):
        paths = self.prepare(1)
        self.record(paths, 1, {"sample": "fail"})
        findings = load(paths["findings"])
        ref = findings["items"][0]["evidence"][0]
        ref["revision"] = 2
        store(paths["findings"], findings)
        record = load(paths["audit"] / "run.json")
        record["sources"].append({**record["sources"][-1], "revision": 2})
        store(paths["audit"] / "run.json", record)
        self.assertIn("source revision", self.check(paths, code=1)["error"])
        ref["revision"] = 1
        store(paths["findings"], findings)
        record["checks"][-1]["scope"] = "第1页标题"
        store(paths["audit"] / "run.json", record)
        self.assertIn("wrong target locator", self.check(paths, code=1)["error"])

    def test_old_findings_cannot_be_attached_to_new_plan(self):
        old = self.prepare(1)
        self.record(old, 1, {"sample": "fail"})
        self.check(old, "--output", old["return"])
        new = self.prepare(2, old["return"])
        self.record(new, 2, {"sample": "pass"})
        shutil.copyfile(old["findings"], new["findings"])
        self.assertIn("do not match", self.check(new, code=1)["error"])

    def test_plan_history_pins_exact_source_version_across_an_omitted_revision(self):
        old = self.prepare(1)
        self.record(old, 1, {"sample": "fail"})
        self.check(old, "--output", old["return"])
        new = self.prepare(2, old["return"])
        brief = load(new["brief"])
        brief["sources"] = []
        store(new["brief"], brief)
        new["plan"].unlink()
        self.cli("plan", new["brief"], "--target", new["report"], "--target-revision", 2,
                 "--previous", old["return"], "--output", new["plan"])
        self.record(new, 2, {"sample": "pass"})
        self.check(new, "--output", new["return"])

        brief = load(old["brief"])
        updated = self.root / "changed-ledger.md"
        updated.write_text("New counts", encoding="utf-8")
        brief["sources"][0]["path"] = updated.name
        amended = self.root / "amended-brief.json"
        store(amended, brief)
        args = ["plan", amended, "--target", new["report"], "--target-revision", 3,
                "--previous", new["return"], "--output", self.root / "plan-3.json"]
        self.assertIn("conflicting bytes", self.cli(*args, code=1)["error"])
        self.cli("plan", amended, "--target", new["report"], "--output", self.root / "unrelated.json")
        updated.write_bytes(self.ledger.read_bytes())
        self.cli(*args[:-1], self.root / "relocated-source.json")
        updated.write_text("New counts", encoding="utf-8")
        brief["sources"][0]["revision"] += 1
        store(amended, brief)
        self.cli(*args)


if __name__ == "__main__":
    unittest.main()
