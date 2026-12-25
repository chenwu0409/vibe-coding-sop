"""Machine anchors: a project without an independent reviewer may bind a review
kind to the current scope hash instead of a person.

The anchor never replaces the evidence, the scope binding, or the acceptance
confirmation. These tests hold those three lines.
"""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sop


class MachineAnchorTests(unittest.TestCase):
    def setUp(self):
        test_temp_root = Path(__file__).resolve().parent / ".test-temp"
        test_temp_root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=test_temp_root)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "项目 with spaces"

    def call(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return sop.main(list(map(str, args)))

    def init(self, profile="M"):
        self.assertEqual(self.call("init", self.root, "--profile", profile,
                                   "--risk", "normal"), 0)

    def config(self):
        return sop.read_json(self.root / ".sop/project.json")

    def save_config(self, config):
        sop.write_json(self.root / ".sop/project.json", config)

    def enable_anchors(self, names):
        config = self.config()
        config["machine_anchor_reviews"] = list(names)
        self.save_config(config)

    def fill_docs(self):
        sections = sop.read_json(sop.PACKAGE / "gates/document-sections.json")
        for path in (self.root / ".sop/docs").glob("*.md"):
            content = "# Test fixture\n" + "".join(
                "\n## " + heading + "\nTest-only fixture, not a real decision.\n"
                for heading in sections[path.stem])
            path.write_text(content, encoding="utf-8")
        requirements = self.root / ".sop/docs/requirements.md"
        requirements.write_text(requirements.read_text(encoding="utf-8") + "\nAC-001\n",
                                encoding="utf-8")

    def baseline(self):
        subprocess.run(["git", "-C", str(self.root), "add", "-A"],
                       check=True, capture_output=True)
        self.assertEqual(self.call("baseline", "--project", self.root,
                                   "--commit-initial"), 0)

    def anchor(self, name, note=None):
        args = ["review-anchor", name, "--project", self.root]
        if note:
            args.extend(["--note", note])
        return self.call(*args)

    def review_record(self, name):
        state = sop.read_json(self.root / ".sop/state.json")
        return state["reviews"][name]

    def check_review(self, name):
        config = self.config()
        spec = sop.requirements(config)
        record = self.review_record(name)
        return sop.check_review(self.root, config, spec, name, record)

    # --- the anchor replaces the reviewer, nothing else ------------------------

    def test_enabled_anchor_satisfies_the_review(self):
        self.init()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        self.assertIsNone(self.check_review("requirements"))
        record = self.review_record("requirements")
        self.assertEqual(record["status"], "snapshot")
        self.assertEqual(record["reviewer"], "")

    def test_anchor_is_rejected_when_the_project_did_not_enable_it(self):
        self.init()
        self.assertEqual(self.anchor("requirements"), 2)
        state = sop.read_json(self.root / ".sop/state.json")
        self.assertEqual(state["reviews"]["requirements"]["status"], "pending")

    def test_anchor_must_not_claim_a_human_reviewer(self):
        self.init()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        state = sop.read_json(self.root / ".sop/state.json")
        state["reviews"]["requirements"]["reviewer"] = "张伟"
        sop.write_json(self.root / ".sop/state.json", state)
        issue = self.check_review("requirements")
        self.assertIsNotNone(issue)
        self.assertIn("不得填写人工评审人", issue)

    def test_acceptance_can_never_be_anchored(self):
        self.init()
        self.enable_anchors(["requirements", "design", "release"])
        config = self.config()
        spec = sop.requirements(config)
        record = {"status": "snapshot", "reviewer": "",
                  "decision": "机器锚点", "evidence": ".sop/reviews/acceptance.md",
                  "sha256": "0" * 64, "scope_sha256": "0" * 64}
        issue = sop.check_review(self.root, config, spec, "acceptance", record)
        self.assertIsNotNone(issue)
        self.assertIn("必须由真人确认", issue)

    def test_acceptance_is_not_offered_as_an_anchor_target(self):
        self.init()
        # The CLI rejects the name before touching the project.
        with self.assertRaises(SystemExit):
            self.call("review-anchor", "acceptance", "--project", self.root)

    # --- the scope binding and the evidence still hold ------------------------

    def test_scope_change_invalidates_the_anchor(self):
        self.init()
        self.fill_docs()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        self.assertIsNone(self.check_review("requirements"))
        (self.root / ".sop/docs/requirements.md").write_text("# Requirement\nChanged.",
                                                             encoding="utf-8")
        issue = self.check_review("requirements")
        self.assertIsNotNone(issue)
        self.assertIn("范围已变化", issue)

    def test_tampered_anchor_evidence_invalidates_the_anchor(self):
        self.init()
        self.fill_docs()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        self.assertIsNone(self.check_review("requirements"))
        path = self.root / ".sop/reviews/requirements.anchor.json"
        path.write_text("{\"review\": \"requirements\", \"anchors\": []}\n", encoding="utf-8")
        issue = self.check_review("requirements")
        self.assertIsNotNone(issue)
        self.assertIn("证据缺失或内容已变化", issue)

    def test_missing_anchor_evidence_invalidates_the_anchor(self):
        self.init()
        self.fill_docs()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        (self.root / ".sop/reviews/requirements.anchor.json").unlink()
        issue = self.check_review("requirements")
        self.assertIsNotNone(issue)
        self.assertIn("证据缺失或内容已变化", issue)

    def test_anchor_without_a_decision_is_rejected(self):
        self.init()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        state = sop.read_json(self.root / ".sop/state.json")
        state["reviews"]["requirements"]["decision"] = ""
        sop.write_json(self.root / ".sop/state.json", state)
        issue = self.check_review("requirements")
        self.assertIsNotNone(issue)
        self.assertIn("缺少 decision", issue)

    # --- the record keeps its history ----------------------------------------

    def test_re_anchoring_appends_to_the_history(self):
        self.init()
        self.enable_anchors(["requirements"])
        self.assertEqual(self.anchor("requirements"), 0)
        self.assertEqual(self.anchor("requirements", note="第二次"), 0)
        path = self.root / ".sop/reviews/requirements.anchor.json"
        record = sop.read_json(path)
        self.assertEqual(len(record["anchors"]), 2)
        self.assertEqual([item["sequence"] for item in record["anchors"]], [1, 2])

    # --- configuration is validated -------------------------------------------

    def test_unknown_anchor_review_name_is_rejected(self):
        self.init()
        config = self.config()
        config["machine_anchor_reviews"] = ["acceptance"]
        self.save_config(config)
        self.assertEqual(self.call("check", "--project", self.root), 2)

    def test_duplicate_anchor_review_names_are_rejected(self):
        self.init()
        config = self.config()
        config["machine_anchor_reviews"] = ["requirements", "requirements"]
        self.save_config(config)
        self.assertEqual(self.call("check", "--project", self.root), 2)

    def test_init_records_an_empty_anchor_declaration(self):
        self.init()
        self.assertEqual(self.config()["machine_anchor_reviews"], [])

    # --- end to end: the anchor closes a stage that a human would close -------

    def test_anchored_review_passes_a_stage_check(self):
        self.init("M")
        self.fill_docs()
        self.enable_anchors(["requirements"])
        self.baseline()
        self.assertEqual(self.call("sync", "--project", self.root, "--stage", "L1"), 0)
        self.assertEqual(self.anchor("requirements"), 0)
        # The anchor writes into .sop, which the source fingerprint excludes,
        # so it does not invalidate its own scope binding.
        self.assertIsNone(self.check_review("requirements"))


if __name__ == "__main__":
    unittest.main()
