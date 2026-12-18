"""Tests for the independent review checker (``skills/independent-review/check_review.py``)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL))
REVIEW = SKILL.parent / "independent-review"
SPEC = importlib.util.spec_from_file_location("check_review", REVIEW / "check_review.py")
cr = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cr)

from wflib.scf_baseline import capture_baseline, delete_marker, write_marker  # noqa: E402

SLUG = "orders"
TASK = "WORKFLOW_HANDOFFS/" + SLUG


class ReviewCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        ceiling = mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(self.root.parent)})
        ceiling.start()  # a temporary folder inside a repository must not count as a git project
        self.addCleanup(ceiling.stop)
        self.put("src/a.py", "one\n")
        self.put("src/b.py", "two\n")
        self.plan(1)
        self.report("S1", 1, ["src/a.py", TASK + "/evidence/x.txt"])
        self.report("S2", 1, ["src/b.py"])

    def put(self, rel, content):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(content, bytes):
            content = (content if isinstance(content, str) else json.dumps(content)).encode("utf-8")
        path.write_bytes(content)

    def plan(self, revision):
        self.put("%s/plan.r%d.approved.json" % (TASK, revision), {
            "revision": revision,
            "acceptance_criteria": [
                {"id": "AC", "verification": {"kind": "command", "instruction": "python check_review.py check " + SLUG}},
                {"id": "WORK", "verification": {"kind": "command", "instruction": "python -m unittest"}}],
            "payload": {"steps": [
                {"id": "REVIEW", "acceptance_refs": ["AC"]}, {"id": "REVIEW2", "acceptance_refs": ["AC"]},
                {"id": "S5", "acceptance_refs": ["WORK"]}, {"id": "MERGE", "acceptance_refs": ["WORK"]}]}})

    def report(self, step, revision, changed, status="PASS", number=1):
        self.put("%s/report.%s.r%d.json" % (TASK, step, number), {
            "artifacts": [{"id": "PLAN", "path": "%s/plan.r%d.approved.json" % (TASK, revision)}],
            "payload": {"plan_ref": "PLAN", "step_id": step, "status": status, "changed_paths": changed}})

    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cr.main([args[0], SLUG, "--root", str(self.root), *args[1:]])
        return code, out.getvalue()

    def activate(self, step, revision=1):
        write_marker(self.root, {
            "schema": 1, "task_id": SLUG, "plan_path": "%s/plan.r%d.approved.json" % (TASK, revision), "plan_sha256": "0" * 64,
            "step_id": step, "allowed_paths": ["src"], "started_at": "2026-01-01T00:00:00Z",
            "baseline": capture_baseline(self.root, ["src"])})

    def finish(self, step, revision=1, status="PASS", number=1):
        self.report(step, revision, [], status, number)
        delete_marker(self.root, SLUG)

    def round(self, number=1, folder="review", start=(), **fields):
        """The next round, as ``start`` writes it, completed by the reviewer."""
        code, out = self.run_tool("start", "--dir", folder, *start)
        self.assertEqual(code, 0, out)
        rel = "%s/%s/review.r%d.json" % (TASK, folder, number)
        record = json.loads((self.root / rel).read_text(encoding="utf-8"))
        record.update(reviewer={"kind": "tool", "name": "reviewer"}, compared="one..two")
        record.update(fields)
        self.put(rel, record)
        return record

    def verdict(self, code, verdict, *texts, folder="review", options=()):
        found, out = self.run_tool("check", "--dir", folder, *options)
        self.assertEqual((found, out.splitlines()[0]), (code, "REVIEW: " + verdict), out)
        for item in texts:
            self.assertIn(item, out)
        return out


def finding(**fields):
    return dict({"id": "F1", "severity": "important", "summary": "wrong total", "status": "open"}, **fields)


class VerdictTests(ReviewCase):
    def test_a_complete_review_passes(self):
        record = self.round()
        self.assertEqual([item["path"] for item in record["files"]], ["src/a.py", "src/b.py"])
        self.verdict(0, "PASS")

    def test_no_review_fails(self):
        self.verdict(1, "FAIL", "no review is recorded")

    def test_a_changed_path_missing_from_the_review_fails(self):
        record = self.round()
        self.put(TASK + "/review/review.r1.json", dict(record, files=record["files"][:1]))
        self.verdict(1, "FAIL", "src/b.py was changed by the task and not reviewed")

    def test_the_work_of_steps_that_did_not_pass_is_required_too(self):
        self.round()
        self.put("src/c.py", "left over\n")
        self.report("S3", 1, ["src/c.py"], status="FAIL")
        self.verdict(1, "FAIL", "src/c.py was changed by the task and not reviewed")

    def test_paths_are_compared_in_one_form(self):
        self.report("S3", 1, ["./src/c.py", "src//d.py", "./" + TASK + "/x.txt"])
        self.assertEqual([item["path"] for item in self.round()["files"]], ["src/a.py", "src/b.py", "src/c.py", "src/d.py"])
        self.verdict(0, "PASS")

    def test_a_review_of_nothing_fails(self):
        for path in (self.root / TASK).glob("report.*.json"):
            path.unlink()
        self.round()
        self.verdict(1, "FAIL", "there is no work to review")

    def test_when_everything_is_excluded_a_person_accepts(self):
        excluded = [{"path": "src/a.py", "reason": "generated"}, {"path": "src/b.py", "reason": "generated"}]
        record = self.round(files=[], excluded=excluded)
        self.verdict(1, "FAIL", "every changed path is excluded")
        self.put(TASK + "/review/review.r1.json", dict(record, acceptance={"accepted_by": "Ann", "statement": "only images"}))
        self.verdict(0, "PASS_WITH_RESERVATIONS", "accepted by Ann")

    def test_without_git_the_check_says_that_it_is_less_strict(self):
        self.round()
        self.verdict(0, "PASS", "NOTE: no git: only the paths named by the step reports were required")
        self.assertEqual(self.run_tool("start", "--base", "main")[0], 2)

    def test_a_path_reviewed_after_its_exclusion_comes_back(self):
        record = self.round()
        self.put(TASK + "/review/review.r1.json", dict(
            record, files=record["files"][:1], excluded=[{"path": "src/b.py", "reason": "generated"}]))
        self.round(2, files=record["files"][1:])
        self.verdict(0, "PASS")
        self.put("src/b.py", "changed\n")
        self.verdict(1, "FAIL", "src/b.py changed after its last review")
        self.assertEqual([item["path"] for item in self.round(3)["files"]], ["src/b.py"])
        self.verdict(0, "PASS")

    def test_a_change_after_the_review_fails_until_a_new_round(self):
        self.round()
        self.put("src/a.py", "changed\n")
        self.verdict(1, "FAIL", "src/a.py changed after its last review")
        record = self.round(2)
        self.assertEqual([item["path"] for item in record["files"]], ["src/a.py"])
        self.verdict(0, "PASS")

    def test_a_file_deleted_after_the_review_fails_until_a_new_round(self):
        self.round()
        (self.root / "src/a.py").unlink()
        self.verdict(1, "FAIL", "src/a.py changed")
        self.assertEqual(self.round(2)["files"], [{"path": "src/a.py", "sha256": None}])
        self.verdict(0, "PASS")
        self.put("src/a.py", "back\n")
        self.verdict(1, "FAIL", "src/a.py changed")

    def test_line_endings_do_not_matter_in_text_and_do_in_binary_files(self):
        self.put("src/b.py", b"\0one\n")
        self.round()
        self.put("src/a.py", b"one\r\n")
        self.verdict(0, "PASS")
        self.put("src/b.py", b"\0one\r\n")
        self.verdict(1, "FAIL", "src/b.py changed")

    def test_the_paths_changed_by_the_active_step_are_required(self):
        self.round()
        self.activate("REVIEW")
        self.verdict(0, "PASS")
        self.put("src/new.py", "new\n")
        self.verdict(1, "FAIL", "src/new.py was changed by the task and not reviewed")

    def test_excluded_paths_are_named(self):
        record = self.round()
        self.put(TASK + "/review/review.r1.json", dict(
            record, files=record["files"][:1], excluded=[{"path": "src/b.py", "reason": "generated"}]))
        self.verdict(0, "PASS", "NOTE: not reviewed: src/b.py (generated)")

    def test_limits_are_named(self):
        self.round(limits=["no network"])
        self.verdict(0, "PASS", "NOTE: limit of round 1: no network")


class FindingTests(ReviewCase):
    def test_open_important_finding_fails_and_minor_is_a_note(self):
        self.round(findings=[finding()])
        self.verdict(1, "FAIL", "F1 (wrong total) is important and open")

    def test_open_minor_finding_is_a_note(self):
        self.round(findings=[finding(severity="minor")])
        self.verdict(0, "PASS", "NOTE: minor, open: F1")

    def test_open_findings_go_to_the_next_round(self):
        self.round(findings=[finding()])
        self.put("src/a.py", "fixed\n")
        record = self.round(2)
        self.assertEqual([item["id"] for item in record["findings"]], ["F1"])
        self.verdict(1, "FAIL", "important and open")
        self.put(TASK + "/review/review.r2.json", dict(record, findings=[finding(status="fixed", check="test_total")]))
        self.verdict(0, "PASS")

    def test_a_finding_left_out_of_the_next_round_stays_open(self):
        self.round(findings=[finding()])
        self.round(2, findings=[])
        self.verdict(1, "FAIL", "important and open")

    def test_settled_findings_need_their_proof(self):
        for fields, message in (
            ({"status": "fixed"}, "without naming the check"),
            ({"status": "rejected"}, "rejected without a reason"),
            ({"status": "accepted", "accepted_by": "Ann"}, "accepted without a reason"),
            ({"status": "accepted", "reason": "later"}, "without naming who accepted it"),
        ):
            with self.subTest(**fields):
                self.setUp()
                self.round(findings=[finding(**fields)])
                self.verdict(1, "FAIL", message)

    def test_rejected_with_a_reason_passes(self):
        self.round(findings=[finding(status="rejected", reason="cannot happen")])
        self.verdict(0, "PASS")

    def test_an_important_finding_accepted_by_a_person_is_a_reservation(self):
        self.round(findings=[finding(status="accepted", reason="later", accepted_by="Ann")])
        self.verdict(0, "PASS_WITH_RESERVATIONS", "accepted by Ann")

    def test_a_finding_is_not_lowered_without_a_reason(self):
        self.round(findings=[finding()])
        record = self.round(2, findings=[finding(severity="minor")])
        self.verdict(2, "BLOCKED", "lowered to minor without a reason")
        self.put(TASK + "/review/review.r2.json", dict(record, findings=[finding(severity="minor", reason="only a label")]))
        self.verdict(0, "PASS")

    def test_files_not_reviewed_in_their_last_form_need_a_person(self):
        record = self.round()
        record["files"][0]["reviewed"] = False
        self.put(TASK + "/review/review.r1.json", record)
        self.verdict(1, "FAIL", "no named person accepted it")
        record["acceptance"] = {"accepted_by": "Ann", "statement": "one word changed"}
        self.put(TASK + "/review/review.r1.json", record)
        self.verdict(0, "PASS_WITH_RESERVATIONS", "src/a.py was not reviewed in its last form, accepted by Ann")
        self.put("src/b.py", "again\n")
        self.round(2)
        self.verdict(0, "PASS_WITH_RESERVATIONS", "accepted by Ann")


class ClosingTests(ReviewCase):
    """After the PASS report of its step a review is history; until then everything that changes counts."""

    def close(self):
        self.activate("REVIEW")
        record = self.round()
        self.assertEqual(record["plan"]["step"], "REVIEW")
        self.finish("REVIEW")

    def test_a_closed_review_stays_valid(self):
        self.close()
        self.put("src/a.py", "another task\n")
        self.verdict(0, "PASS", "closed by the report of step REVIEW")
        self.verdict(1, "FAIL", "src/a.py changed after its last review", options=("--open",))

    def test_a_failed_or_missing_report_does_not_close(self):
        self.activate("REVIEW")
        self.round()
        self.put("src/a.py", "changed\n")
        self.verdict(1, "FAIL", "src/a.py changed")
        self.finish("REVIEW", status="FAIL")
        self.verdict(1, "FAIL", "src/a.py changed")

    def test_the_latest_report_decides(self):
        self.close()
        self.report("REVIEW", 1, [], "FAIL", number=10)
        self.report("REVIEW", 1, [], "PASS", number=9)
        self.put("src/a.py", "changed\n")
        self.verdict(1, "FAIL", "src/a.py changed")

    def test_a_report_of_a_later_revision_closes(self):
        self.activate("REVIEW")
        self.round()
        self.plan(2)
        self.finish("REVIEW", revision=2)
        self.put("src/a.py", "another task\n")
        self.verdict(0, "PASS", "closed by the report of step REVIEW")

    def test_a_step_that_runs_again_opens_its_review(self):
        self.close()
        self.activate("REVIEW")
        self.put("src/a.py", "changed\n")
        self.verdict(1, "FAIL", "src/a.py changed")

    def test_a_work_step_does_not_hold_a_review(self):
        self.activate("S5")
        code, out = self.run_tool("start")
        self.assertEqual(code, 2)
        self.assertIn("S5", out)
        self.assertFalse((self.root / TASK / "review").exists())

    def test_a_review_without_its_step_says_that_it_never_closes(self):
        self.round()
        self.verdict(0, "PASS", "no round was started in the review step")

    def test_a_round_during_a_later_step(self):
        self.close()
        self.activate("MERGE")
        self.put("src/a.py", "conflict solved\n")
        self.verdict(1, "FAIL", "src/a.py changed", options=("--open",))
        record = self.round(2)
        self.assertEqual(([item["path"] for item in record["files"]], record["plan"]["step"]), (["src/a.py"], None))
        self.verdict(0, "PASS", options=("--open",))
        self.verdict(0, "PASS", "closed by the report of step REVIEW")

    def test_a_report_of_an_earlier_revision_does_not_close(self):
        self.plan(2)
        self.activate("REVIEW", revision=2)
        self.round()
        self.finish("REVIEW", revision=1)
        self.put("src/a.py", "changed\n")
        self.verdict(1, "FAIL", "src/a.py changed")

    def test_an_open_finding_fails_also_when_closed(self):
        self.activate("REVIEW")
        self.round(findings=[finding()])
        self.finish("REVIEW")
        self.verdict(1, "FAIL", "important and open")

    def test_reservations_stay_when_closed(self):
        self.activate("REVIEW")
        record = self.round(acceptance={"accepted_by": "Ann", "statement": "one word"})
        record["files"][0]["reviewed"] = False
        self.put(TASK + "/review/review.r1.json", record)
        self.finish("REVIEW")
        self.verdict(0, "PASS_WITH_RESERVATIONS", "accepted by Ann")

    def test_a_round_before_the_integration_after_closing(self):
        self.close()
        self.put("src/a.py", "conflict solved\n")
        self.round(2)
        self.verdict(0, "PASS", options=("--open",))

    def test_another_review_step_needs_its_own_folder(self):
        self.activate("REVIEW")
        self.round()
        self.activate("REVIEW2")
        code, out = self.run_tool("start")
        self.assertEqual(code, 2)
        self.assertIn("--dir", out)


class IdentifierTests(ReviewCase):
    def test_an_id_stands_for_one_finding(self):
        self.round(findings=[finding(status="accepted", reason="rare", accepted_by="Ann")])
        self.round(2, findings=[finding(summary="another defect", status="fixed", check="c")])
        self.verdict(2, "BLOCKED", "F1", "another finding")

    def test_start_names_the_ids_in_use(self):
        self.round(findings=[finding(status="accepted", reason="rare", accepted_by="Ann"), finding(id="F2")])
        self.assertIn("F1, F2", self.run_tool("start")[1])


class RevisionTests(ReviewCase):
    def test_only_the_work_since_a_revision(self):
        self.plan(2)
        self.report("C1", 2, ["src/c.py"])
        self.put("src/c.py", "three\n")
        folder = "change/review-r2"
        record = self.round(folder=folder, start=("--from-revision", "2"))
        self.assertEqual([item["path"] for item in record["files"]], ["src/c.py"])
        self.assertEqual(record["plan"], {"path": TASK + "/plan.r2.approved.json", "step": None, "from_revision": 2})
        self.verdict(0, "PASS", "NOTE: only the work since plan revision 2 was required", folder=folder)

    def test_a_revision_that_does_not_exist_is_blocked(self):
        self.assertEqual(self.run_tool("start", "--from-revision", "2")[0], 2)
        self.round(plan={"path": TASK + "/plan.r1.approved.json", "step": None, "from_revision": 2})
        self.verdict(2, "BLOCKED", "from_revision")

    def test_the_newest_plan_is_named_by_number(self):
        self.plan(2)
        self.plan(10)
        self.assertEqual(self.round()["plan"]["path"], TASK + "/plan.r10.approved.json")


@unittest.skipUnless(shutil.which("git"), "git is not available")
class GitTests(ReviewCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.commit()

    def git(self, *args):
        done = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
        return done.stdout.decode("utf-8").strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "work")
        return self.git("rev-parse", "HEAD")

    BASE = ("--base", "main")

    def test_contents_that_are_not_committed_cannot_be_integrated(self):
        self.work("defect\n")
        self.put("src/a.py", "corrected\n")
        self.round(start=self.BASE)
        self.verdict(0, "PASS", "not committed yet: src/a.py")
        self.verdict(1, "FAIL", "src/a.py is not committed", options=("--open",))
        self.commit()
        self.assertNotIn("not committed", self.verdict(0, "PASS", options=("--open",)))

    def test_a_change_undone_only_in_the_folder_cannot_be_integrated(self):
        self.branch()
        self.put("src/a.py", "work\n")
        self.put("src/c.py", "defect\n")
        self.commit()
        (self.root / "src/c.py").unlink()
        self.round(start=self.BASE)
        self.verdict(1, "FAIL", "src/c.py is not committed", options=("--open",))

    def test_files_of_the_method_itself_are_not_work(self):
        self.work()
        for path in (".agent-workflow/hook-state.json", ".agent-workflow/hook.log", "skills/x/__pycache__/x.cpython-314.pyc"):
            self.put(path, "1\n")
        self.put(".agent-workflow/detectors.json", "{}\n")
        self.assertEqual(self.paths(self.round(start=self.BASE)), [".agent-workflow/detectors.json", "src/a.py"])

    def branch(self):
        """The project as it is becomes ``main``; the work continues on a branch."""
        self.git("branch", "-M", "main")
        self.git("checkout", "-qb", "work")

    def work(self, content="work\n"):
        self.branch()
        self.put("src/a.py", content)
        return self.commit()

    def paths(self, record):
        return [item["path"] for item in record["files"]]

    def test_the_first_round_needs_the_base(self):
        self.work()
        code, out = self.run_tool("start")
        self.assertEqual(code, 2)
        self.assertIn("--base", out)

    def test_only_what_the_branch_brings_is_required(self):
        head = self.work()
        record = self.round(start=self.BASE)
        self.assertEqual(self.paths(record), ["src/a.py"])
        self.assertEqual((record["target"], record["base"], record["head"]),
                         ("refs/heads/main", self.git("rev-parse", "main"), head))
        self.verdict(0, "PASS")

    def test_uncommitted_untracked_and_committed_changes_are_required(self):
        self.work()
        self.put("src/b.py", "not committed\n")
        self.put("src/helper \u00e8.py", "not added\n")
        self.assertEqual(self.paths(self.round(start=self.BASE)), ["src/a.py", "src/b.py", "src/helper \u00e8.py"])
        self.verdict(0, "PASS")
        self.commit()
        self.verdict(0, "PASS")  # the same contents, now committed
        self.put("src/late.py", "late\n")
        self.verdict(1, "FAIL", "src/late.py was changed by the task and not reviewed")
        self.commit()
        self.verdict(1, "FAIL", "src/late.py was changed by the task and not reviewed")
        self.assertEqual(self.paths(self.round(2)), ["src/late.py"])
        self.verdict(0, "PASS")

    def test_ignored_files_are_not_part_of_the_work(self):
        self.put(".gitignore", "*.log\n")
        self.commit()
        self.work()
        self.put("x.log", "noise\n")
        self.assertEqual(self.paths(self.round(start=self.BASE)), ["src/a.py"])

    def test_the_work_of_others_is_not_required(self):
        self.work()
        self.git("checkout", "-q", "main")
        self.put("src/other.py", "others\n")
        self.commit()
        self.git("checkout", "-q", "work")
        self.assertEqual(self.paths(self.round(start=self.BASE)), ["src/a.py"])
        self.git("merge", "-q", "--no-edit", "main")
        self.assertTrue((self.root / "src/other.py").is_file())
        self.verdict(0, "PASS")

    def test_a_reviewed_file_that_others_changed_too_is_read_again(self):
        self.work("one\ntwo\n")
        self.round(start=self.BASE)
        self.put("src/a.py", "zero\none\ntwo\n")
        self.commit()
        self.verdict(1, "FAIL", "src/a.py changed after its last review")

    def test_a_rewritten_branch_with_the_same_contents_stays_reviewed(self):
        self.work()
        self.round(start=self.BASE)
        self.git("commit", "-q", "--amend", "-m", "other words")
        self.verdict(0, "PASS")

    def test_a_change_that_was_undone_is_not_required(self):
        self.work()
        self.put("src/c.py", "c\n")
        self.round(start=self.BASE)
        (self.root / "src/c.py").unlink()
        self.verdict(0, "PASS")

    def test_a_finished_task_stays_valid_after_the_integration(self):
        self.branch()
        self.activate("REVIEW")
        self.put("src/a.py", "work\n")
        self.round(start=self.BASE)
        self.verdict(0, "PASS")
        self.finish("REVIEW")
        self.commit()
        self.verdict(0, "PASS", options=("--open",))
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--squash", "work")
        self.commit()
        self.put("src/b.py", "another task\n")
        self.put("src/a.py", "another task\n")
        self.commit()
        self.verdict(0, "PASS", "closed by the report of step REVIEW")

    def test_the_base_cannot_move_between_rounds(self):
        self.work()
        record = self.round(start=self.BASE, files=[])
        self.verdict(1, "FAIL", "src/a.py was changed by the task and not reviewed")
        self.assertEqual(self.run_tool("start", "--base", "HEAD")[0], 2)
        head = self.git("rev-parse", "HEAD")
        self.put(TASK + "/review/review.r2.json", dict(record, round=2, target=head, base=head))
        self.verdict(2, "BLOCKED", "another target")

    def test_relative_references_are_stored_as_commits(self):
        self.branch()
        base = self.git("rev-parse", "HEAD")
        self.put("src/a.py", "work\n")
        self.commit()
        self.assertEqual(self.round(start=("--base", "HEAD~1"))["target"], base)
        self.put("src/b.py", "more\n")
        self.commit()
        self.verdict(1, "FAIL", "src/b.py was changed by the task and not reviewed")

    def test_the_present_branch_is_stored_as_a_commit(self):
        self.branch()
        head = self.git("rev-parse", "HEAD")
        for reference in ("HEAD", "work", "@"):
            self.assertEqual(self.round(start=("--base", reference))["target"], head)
            (self.root / TASK / "review/review.r1.json").unlink()

    def test_work_that_does_not_differ_is_no_review(self):
        self.branch()
        self.round(start=self.BASE)
        self.verdict(1, "FAIL", "there is no work to review")

    def test_unknown_bases_are_blocked(self):
        self.work()
        for reference in ("nothing", "--output=x", "1" * 40):
            self.assertEqual(self.run_tool("start", "--base=" + reference)[0], 2)
        self.round(start=self.BASE)
        self.git("branch", "-D", "main")
        self.verdict(2, "BLOCKED", "refs/heads/main")

    def test_histories_without_a_common_commit_are_blocked(self):
        self.work()
        self.git("checkout", "-q", "--orphan", "alone")
        self.commit()
        code, out = self.run_tool("start", *self.BASE)
        self.assertEqual(code, 2)
        self.assertIn("no common commit", out)

    def test_other_tasks_are_not_part_of_the_work(self):
        self.work()
        self.put("WORKFLOW_HANDOFFS/other/note.md", "another task\n")
        self.commit()
        self.assertEqual(self.paths(self.round(start=self.BASE)), ["src/a.py"])

    @unittest.skipIf(os.name == "nt", "not possible in Windows file names")
    def test_unusual_names(self):
        self.branch()
        names = ["a:b.txt", "back\\slash.txt", "new\nline.txt", " space.txt"]
        for name in names:
            self.put(name, "x\n")
        self.commit()
        self.assertEqual(self.paths(self.round(start=self.BASE)), sorted(names))
        self.verdict(0, "PASS")
        self.assertEqual(self.run_tool("start")[0], 0)

    def test_a_symbolic_link_is_compared_by_its_destination(self):
        self.branch()
        try:
            os.symlink("a.py", str(self.root / "src/link.py"))
        except OSError:
            self.skipTest("symbolic links are not allowed here")
        self.round(start=self.BASE)
        self.verdict(0, "PASS")
        (self.root / "src/link.py").unlink()
        os.symlink("../../outside", str(self.root / "src/link.py"))
        self.verdict(1, "FAIL", "src/link.py changed after its last review")

    def test_git_that_appears_later_needs_the_base(self):
        hidden = self.root / "hidden"
        (self.root / ".git").rename(hidden)
        self.round()
        self.verdict(0, "PASS", "no git")
        hidden.rename(self.root / ".git")
        self.verdict(1, "FAIL", "--base")
        self.work()
        self.assertEqual(self.run_tool("start")[0], 2)
        self.round(2, start=self.BASE)
        self.verdict(0, "PASS")
        (self.root / ".git").rename(hidden)
        self.verdict(2, "BLOCKED", "git")

    def test_a_repository_without_commits_counts_as_no_git(self):
        shutil.rmtree(str(self.root / ".git"), onerror=_writable)
        self.git("init", "-q")
        self.round()
        self.verdict(0, "PASS", "no git")

    def test_a_project_in_a_subfolder_of_the_repository(self):
        self.branch()
        top, self.root = self.root, self.root / "project"
        self.put("src/a.py", "one\n")
        self.plan(1)
        (top / "outside.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.paths(self.round(start=self.BASE)), ["src/a.py"])
        self.verdict(0, "PASS")
        self.commit()
        out = self.verdict(0, "PASS")
        self.assertNotIn("outside", out)


def _writable(function, path, _error):
    """Objects of git are read-only on Windows."""
    os.chmod(path, 0o700)
    function(path)


class InputTests(ReviewCase):
    def test_an_unfinished_round_is_blocked(self):
        self.assertEqual(self.run_tool("start")[0], 0)
        self.verdict(2, "BLOCKED", "reviewer")
        self.assertEqual(self.run_tool("start")[0], 2)

    def test_malformed_rounds_are_blocked(self):
        good = self.round()
        for name, fields in (
            ("version", {"record_version": "9"}), ("task", {"task_id": "other"}), ("round", {"round": 2}),
            ("date", {"created_at": "yesterday"}), ("compared", {"compared": " "}), ("files", {"files": "all"}),
            ("outside", {"files": [{"path": "../x", "sha256": None}]}),
            ("absolute", {"files": [{"path": "/etc/x", "sha256": None}]}),
            ("no digest", {"files": [{"path": "src/a.py"}]}),
            ("twice", {"files": good["files"] + good["files"]}),
            ("no reason", {"excluded": [{"path": "src/z.py"}]}),
            ("severity", {"findings": [finding(severity="big")]}), ("status", {"findings": [finding(status="done")]}),
            ("same id", {"findings": [finding(), finding()]}), ("limits", {"limits": "none"}),
            ("revision", {"plan": {"path": "x", "step": None, "from_revision": 0}}), ("no step", {"plan": {"path": "x", "from_revision": 1}}),
            ("half a range", {"target": "refs/heads/main"}),
        ):
            with self.subTest(name):
                self.put(TASK + "/review/review.r1.json", dict(good, **fields))
                self.verdict(2, "BLOCKED")
        self.put(TASK + "/review/review.r1.json", "{")
        self.verdict(2, "BLOCKED")

    def test_a_missing_round_is_blocked(self):
        self.round()
        (self.root / TASK / "review/review.r1.json").rename(self.root / TASK / "review/review.r2.json")
        self.verdict(2, "BLOCKED", "without gaps")

    def test_unknown_task_and_folders_outside_the_task_are_blocked(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cr.main(["check", "nothing", "--root", str(self.root)]), 2)
        self.assertIn("task folder not found", err.getvalue())
        for folder in ("../other", "/tmp", "C:\\x"):
            self.assertEqual(self.run_tool("check", "--dir", folder)[0], 2)

    def test_a_changed_folder_must_be_explained(self):
        (self.root / "vendor").mkdir()
        self.report("S3", 1, ["vendor"])
        record = self.round()
        self.assertEqual([item["path"] for item in record["excluded"]], ["vendor"])
        self.verdict(2, "BLOCKED", "excluded without a reason")


class MethodTests(unittest.TestCase):
    """The review is an ordinary step: the validator and the certifier do not know about it."""

    COMMAND = "python skills/independent-review/check_review.py check %s"

    @staticmethod
    def change_assurance():
        spec = importlib.util.spec_from_file_location(
            "certify_scenarios", SKILL.parent / "change-assurance" / "test_certify_change.py")
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(SKILL.parent / "change-assurance"))
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path.pop(0)
        return module

    def test_a_plan_with_a_review_step_validates(self):
        try:
            import jsonschema  # noqa: F401
        except ImportError:
            self.skipTest("jsonschema is not installed")
        import validate_handoff as vh

        plan = json.loads((SKILL / "templates" / "plan.template.json").read_text(encoding="utf-8"))
        plan = json.loads(json.dumps(plan).replace("<FILL", "filled").replace(">", ""))
        verification = {"kind": "command", "instruction": self.COMMAND % plan["task_id"], "expected_result": "REVIEW: PASS",
                        "match": {"exit_code": 0, "regex": "REVIEW: PASS"}}
        folder = "WORKFLOW_HANDOFFS/%s/review" % plan["task_id"]
        plan["scope"]["allowed_paths"].append(folder)
        plan["acceptance_criteria"].append({"id": "AC2", "condition": "The work is reviewed.", "verification": verification})
        work = plan["payload"]["steps"][0]
        work["paths"] = plan["scope"]["allowed_paths"][:1]
        plan["payload"]["steps"].append({
            "id": "review", "action": "Independent review and its corrections.", "paths": work["paths"] + [folder],
            "depends_on": [work["id"]], "acceptance_refs": ["AC2"], "verification": verification})
        self.assertEqual(vh.validate_handoff(plan, vh.schema_for(plan)), [])

    def test_a_change_with_a_review_step_is_certified(self):
        ca = self.change_assurance()
        docs = ca.make_documents()
        review = ca.step("C2-REVIEW", ["src/orders", "tests/orders", ca.BASE + "/change"], ["CR1"], ["C2-CHANGE"])
        steps = docs[ca.NEW_PLAN]["payload"]["steps"]
        steps.insert([item["id"] for item in steps].index("C3-VERIFY"), review)
        docs[ca.BASE + "/report.C2-REVIEW.r1.json"] = ca.report(
            ca.NEW_PLAN, "C2-REVIEW", "2026-01-02T10:15:00Z",
            changed=["src/orders/service.py", ca.BASE + "/change/review-r2/review.r1.json"])
        docs[ca.RECORD]["replan"].append(
            {"step_id": "C2-REVIEW", "disposition": "added", "role": "change", "reason": "Independent review."})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, document in docs.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")
            certificate = ca.cc.certify(root / ca.RECORD, root, root / ca.BASE)
        self.assertEqual(certificate["verdict"], "CERTIFIED", certificate["gates"])

    def test_a_later_change_to_reviewed_work_is_certified(self):
        """The review step of the delivered plan is reopened; its own criterion still passes because it is closed."""
        ca = self.change_assurance()
        docs = ca.make_documents()
        first, second = ca.BASE + "/review", ca.BASE + "/change/review-r2"
        old, new = docs[ca.OLD_PLAN]["payload"]["steps"], docs[ca.NEW_PLAN]["payload"]["steps"]
        reviewed = ca.step("R", ["src/orders", first], ["REV"], ["S1"])
        old.insert(1, reviewed)
        new.insert(1, reviewed)
        again = ca.step("C2-REVIEW", ["src/orders", "tests/orders", second], ["CR1"], ["C2-CHANGE"])
        new.insert([item["id"] for item in new].index("C3-VERIFY"), again)
        next(item for item in new if item["id"] == "C3-VERIFY")["acceptance_refs"].append("REV")
        for path in (ca.OLD_PLAN, ca.NEW_PLAN):
            docs[path]["acceptance_criteria"].append({"id": "REV"})
        docs[ca.BASE + "/report.R.r1.json"] = ca.report(ca.OLD_PLAN, "R", "2026-01-01T09:05:00Z")
        docs[ca.BASE + "/report.C2-REVIEW.r1.json"] = ca.report(
            ca.NEW_PLAN, "C2-REVIEW", "2026-01-02T10:15:00Z", changed=["src/orders/service.py", second + "/review.r1.json"])
        record = docs[ca.RECORD]
        record["replan"] += [
            {"step_id": "C2-REVIEW", "disposition": "added", "role": "change", "reason": "Independent review."},
            {"step_id": "R", "disposition": "reopened", "reason": "R reviewed src/orders."}]
        record["reverification"].append({"step_id": "R", "by_step": "C3-VERIFY"})
        digest = "0" * 64
        rounds = {"record_version": "1.0", "task_id": ca.TASK, "round": 1, "created_at": "2026-01-01T09:04:00Z",
                  "plan": {"path": ca.OLD_PLAN, "step": "R", "from_revision": 1}, "target": None, "base": None, "head": None,
                  "reviewer": {"kind": "human", "name": "Ann"}, "compared": "all",
                  "files": [{"path": "src/orders/service.py", "sha256": digest}], "findings": []}
        docs[first + "/review.r1.json"] = rounds
        docs["src/orders/service.py"] = "changed since\n"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(Path(tmp).resolve().parent)}):
            root = Path(tmp).resolve()
            for rel, document in docs.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cr.main(["check", ca.TASK, "--root", str(root)]), 0)
                self.assertEqual(cr.main(["check", ca.TASK, "--root", str(root), "--open"]), 1)
            certificate = ca.cc.certify(root / ca.RECORD, root, root / ca.BASE)
        self.assertEqual(certificate["verdict"], "CERTIFIED", certificate["gates"])

    def test_the_rule_is_where_each_role_reads_it(self):
        base = SKILL.parent.parent
        if not (base / "VERSION").is_file() or not (base / "MANIFEST.json").is_file():
            self.skipTest("an installed project may customize these files")
        for rel in ("agents/planner.agent.md", "agents/executor.agent.md", *(
                "skills/%s/SKILL.md" % name for name in ("agent-workflow", "approval-gate", "change-assurance", "create-plan"))):
            self.assertIn("independent-review/SKILL.md", (base / rel).read_text(encoding="utf-8"), rel)


class ExampleTests(ReviewCase):
    def test_the_example_is_a_valid_round(self):
        example = json.loads((REVIEW / "review-record.example.json").read_text(encoding="utf-8"))
        self.put("r.json", example)
        record = cr.load_round(self.root / "r.json", example["round"], example["task_id"])
        self.assertEqual(len(record["findings"]), 2)


if __name__ == "__main__":
    unittest.main()
