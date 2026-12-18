"""Independent review checker.

The work of a task is compared by content. With git it is what the branch would bring into its integration branch
now: the files that differ from the merge base, committed or not, and the untracked files that are not ignored.
Without git it is what the step reports name.

``start`` writes the skeleton of the next review round of a task; ``check`` decides, from the persisted rounds
only, whether the delivered work was reviewed, its important findings are settled and nothing changed since.
It only reads (files and git), and it does not prove that the review was good or that a named person is real.
Standard library only; Python >= 3.9.

Exit codes: 0 passed (possibly with reservations), 1 failed, 2 blocked (missing, unreadable or malformed input).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-workflow"))

from wflib.common import (  # noqa: E402
    STATE_DIR, WORKFLOW_DIR, WfError, dump_json, find_project_root, git_available, load_json, normalized_sha256_bytes, parse_ts, run_git,
    sha256_bytes, task_dir, utc_now,
)
from wflib.scf_baseline import compute_changed_paths, read_marker  # noqa: E402

RECORD_VERSION = "1.0"
REVIEWER_KINDS = ("tool", "agent", "human")
SEVERITIES = ("important", "minor")
STATUSES = ("open", "fixed", "rejected", "accepted")
REPORT_RE = re.compile(r"report\..+\.r([1-9]\d*)\.json")
ROUND_RE = re.compile(r"review\.r([1-9]\d*)\.json")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
PLACEHOLDER = "<FILL"
FOLDER = "folder"
HOOK_FILES = (STATE_DIR + "/hook-state.json", STATE_DIR + "/hook.log")  # rewritten whenever a guard hook runs


class Blocked(Exception):
    """Input that cannot be judged: exit code 2, never a failed review."""


# --------------------------------------------------------------------------- reading

def text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and PLACEHOLDER not in value


def need(condition: bool, message: str) -> None:
    if not condition:
        raise Blocked(message)


def project_path(value: Any, label: str) -> str:
    """A path inside the project in one form (``./a//b`` is ``a/b``); every other name is taken as it is."""
    need(isinstance(value, str) and value != "", "%s: invalid path %r" % (label, value))
    parts = PurePosixPath(value).parts
    need(bool(parts) and not value.startswith("/") and ".." not in parts and not (os.name == "nt" and PureWindowsPath(value).drive),
         "%s: path outside the project: %s" % (label, value))
    return "/".join(parts)


def digest(root: Path, rel: str) -> Optional[str]:
    """SHA-256 of a file, None when nothing is there. Line endings of text are folded: a checkout may change them."""
    path = root / rel
    if path.is_symlink():
        return sha256_bytes(b"link:" + os.fsencode(os.readlink(str(path))))
    if path.is_dir():
        return FOLDER
    if not path.exists():
        return None
    data = path.read_bytes()
    return sha256_bytes(data) if b"\0" in data[:8192] else normalized_sha256_bytes(data)


def review_dir(root: Path, slug: str, relative: str) -> Path:
    parts = PurePosixPath(relative).parts
    need(bool(parts) and not relative.startswith("/") and ".." not in parts and "\\" not in relative and ":" not in relative,
         "--dir must be a folder inside the task folder: %s" % relative)
    return task_dir(root, slug).joinpath(*parts)


def round_files(folder: Path) -> List[Path]:
    """The rounds in order; a gap means that a round was removed."""
    found = {}
    for path in folder.glob("review.r*.json") if folder.is_dir() else ():
        match = ROUND_RE.fullmatch(path.name)
        need(match is not None, "%s: the name must be review.r<N>.json" % path.name)
        found[int(match.group(1))] = path  # type: ignore[union-attr]
    need(sorted(found) == list(range(1, len(found) + 1)), "the review rounds are not numbered 1..N without gaps")
    return [found[number] for number in sorted(found)]


def rows(record: Dict[str, Any], key: str, label: str) -> List[Dict[str, Any]]:
    value = record.get(key, [])
    need(isinstance(value, list) and all(isinstance(item, dict) for item in value), "%s: %s must be a list of objects" % (label, key))
    return value


def load_round(path: Path, number: int, slug: str) -> Dict[str, Any]:
    record = load_json(path)
    label = path.name
    need(isinstance(record, dict), "%s: not a JSON object" % label)
    need(record.get("record_version") == RECORD_VERSION, "%s: unsupported record_version" % label)
    need(record.get("task_id") == slug, "%s: belongs to another task" % label)
    need(record.get("round") == number, "%s: round differs from the file name" % label)
    try:
        parse_ts(record.get("created_at"))
    except ValueError as error:
        raise Blocked("%s: created_at: %s" % (label, error)) from error
    plan = record.get("plan")
    need(isinstance(plan, dict), "%s: plan is missing" % label)
    project_path(plan.get("path"), label)
    need("step" in plan and (plan["step"] is None or text(plan["step"])), "%s: plan.step must name the review step, or be null" % label)
    need(isinstance(plan.get("from_revision"), int) and plan["from_revision"] >= 1, "%s: plan.from_revision must be a number from 1" % label)
    git = [record.get(key) for key in ("target", "base", "head")]
    need(all(item is None for item in git) or (text(git[0]) and all(isinstance(item, str) and COMMIT_RE.fullmatch(item) for item in git[1:])),
         "%s: target, base and head go together: a branch or commit and two full commit ids, or three nulls without git" % label)
    reviewer = record.get("reviewer")
    need(isinstance(reviewer, dict) and reviewer.get("kind") in REVIEWER_KINDS and text(reviewer.get("name")),
         "%s: reviewer needs a kind (%s) and a name" % (label, ", ".join(REVIEWER_KINDS)))
    need(text(record.get("compared")), "%s: compared must say what was read (for example the two commits)" % label)
    limits = record.get("limits", [])
    need(isinstance(limits, list) and all(text(item) for item in limits), "%s: limits must be a list of texts" % label)
    seen = set()
    for key in ("files", "excluded"):
        for item in rows(record, key, label):
            item["path"] = project_path(item.get("path"), label)
            need(item["path"] not in seen, "%s: %s is listed twice" % (label, item["path"]))
            seen.add(item["path"])
            if key == "excluded":
                need(text(item.get("reason")), "%s: %s is excluded without a reason" % (label, item["path"]))
                continue
            need("sha256" in item and (item["sha256"] is None or re.fullmatch(r"[0-9a-f]{64}", str(item["sha256"])) is not None),
                 "%s: %s needs a sha256 (null for a deleted file)" % (label, item["path"]))
            need(isinstance(item.get("reviewed", True), bool), "%s: %s: reviewed must be true or false" % (label, item["path"]))
    ids = set()
    for item in rows(record, "findings", label):
        need(text(item.get("id")) and item["id"] not in ids, "%s: each finding needs its own id" % label)
        ids.add(item["id"])
        need(item.get("severity") in SEVERITIES, "%s: %s: severity must be %s" % (label, item["id"], " or ".join(SEVERITIES)))
        need(item.get("status") in STATUSES, "%s: %s: status must be one of %s" % (label, item["id"], ", ".join(STATUSES)))
        need(text(item.get("summary")), "%s: %s has no summary" % (label, item["id"]))
    return record


# --------------------------------------------------------------------------- what had to be reviewed

def plan_revision(root: Path, report: Dict[str, Any], name: str) -> int:
    reference = report["payload"]["plan_ref"]
    for artifact in report["artifacts"]:
        if artifact["id"] == reference:
            return int(load_json(root / project_path(artifact["path"], name))["revision"])
    raise Blocked("%s: plan_ref names no artifact" % name)


def approved_plans(root: Path, slug: str) -> List[Tuple[int, Path]]:
    found = sorted((load_json(path)["revision"], path) for path in task_dir(root, slug).glob("plan.r*.approved.json"))
    need(bool(found), "task %s has no approved plan" % slug)
    return found


def git(root: Path, *args: str) -> str:
    result = run_git(root, *args, timeout=120)
    need(result is not None and result[0] == 0, "`git %s` failed" % " ".join(args))
    return result[1]  # type: ignore[index]


def commit_id(root: Path, reference: str) -> Optional[str]:
    """The full id of a commit, None when git does not know it."""
    if reference.startswith("-"):
        return None
    result = run_git(root, "rev-parse", "--verify", "--quiet", reference + "^{commit}")
    return result[1].strip() if result is not None and result[0] == 0 else None


def has_git(root: Path) -> bool:
    """A repository without commits has nothing to compare with: it counts as a project without git."""
    return git_available(root) and commit_id(root, "HEAD") is not None


def stored_target(root: Path, reference: str) -> str:
    """The full name of another branch or of a tag, which is followed when it moves; everything else is a fixed commit."""
    commit = commit_id(root, reference)
    need(commit is not None, "--base: git does not know %s" % reference)
    named = run_git(root, "rev-parse", "--symbolic-full-name", reference)
    name = named[1].strip() if named is not None and named[0] == 0 else ""
    present = run_git(root, "symbolic-ref", "--quiet", "HEAD")
    own = present[1].strip() if present is not None and present[0] == 0 else "HEAD"
    return name if name.startswith("refs/") and name != own else commit  # type: ignore[return-value]


def merge_base(root: Path, target: str) -> str:
    commit = commit_id(root, target)
    need(commit is not None, "git does not know %s, the branch this work goes into; fetch it, or start a review in another folder" % target)
    result = run_git(root, "merge-base", commit, "HEAD")  # type: ignore[arg-type]
    need(result is not None and result[0] == 0 and bool(result[1].strip()),
         "%s and the present commit have no common commit (a shallow clone?)" % target)
    return result[1].split()[0]  # type: ignore[index]


def work_from_git(root: Path, target: str) -> List[str]:
    names = git(root, "diff", "--name-only", "--relative", "--no-renames", "-z", merge_base(root, target), "--").split("\0")
    return git_paths(names + untracked(root))


def uncommitted(root: Path) -> List[str]:
    """Paths whose content in the project folder is not the one of the present commit."""
    return git_paths(git(root, "diff", "--name-only", "--relative", "--no-renames", "-z", "HEAD", "--").split("\0") + untracked(root))


def untracked(root: Path) -> List[str]:
    """New files that are not ignored, without the bytecode that running the method's own scripts leaves."""
    names = git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
    return [name for name in names if "__pycache__" not in name.split("/")]


def git_paths(names: List[str]) -> List[str]:
    need(not any("\ufffd" in name for name in names), "a file name is not UTF-8: rename it")
    return own_work(name.rstrip("/") for name in names if name)


def work_from_reports(root: Path, slug: str, from_revision: int) -> List[str]:
    """Whatever the outcome of a step, its edits stay in the project: reports of every status count."""
    paths = set()
    for path in sorted(task_dir(root, slug).glob("report.*.json")):
        report = load_json(path)
        if plan_revision(root, report, path.name) >= from_revision:
            paths.update(project_path(item, path.name) for item in report["payload"]["changed_paths"])
    marker = read_marker(root, slug)
    if marker is not None:
        paths.update(project_path(item, "active step") for item in compute_changed_paths(root, marker))
    return own_work(paths)


def own_work(paths: Iterable[str]) -> List[str]:
    return sorted({path for path in paths if not path.startswith(WORKFLOW_DIR + "/") and path not in HOOK_FILES})


# --------------------------------------------------------------------------- what the rounds say

def load_rounds(root: Path, slug: str, folder: Path) -> List[Dict[str, Any]]:
    records = [load_round(path, number, slug) for number, path in enumerate(round_files(folder), 1)]
    need(len({record["target"] for record in records} - {None}) <= 1, "a round names another target: each review has its own folder (--dir)")
    need(len({record["plan"]["step"] for record in records} - {None}) <= 1, "a round names another step: each review step has its own folder (--dir)")
    return records


def last_value(records: List[Dict[str, Any]], read: Callable[[Dict[str, Any]], Any]) -> Any:
    return next((read(record) for record in reversed(records) if read(record) is not None), None)


def replay(records: List[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
    """Reviewed files (with the acceptance of their round) and excluded paths: the last round that names a path wins."""
    files: Dict[str, Dict[str, Any]] = {}
    excluded: Dict[str, str] = {}
    for record in records:
        for item in record.get("files", []):
            files[item["path"]] = dict(item, acceptance=record.get("acceptance"))
            excluded.pop(item["path"], None)
        for item in record.get("excluded", []):
            excluded[item["path"]] = item["reason"]
            files.pop(item["path"], None)
    return files, excluded


def last_status(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Every finding as the last round that names it left it."""
    findings: Dict[str, Dict[str, Any]] = {}
    for record in records:
        for item in record.get("findings", []):
            earlier = findings.get(item["id"])
            need(earlier is None or earlier["summary"] == item["summary"],
                 "%s already names another finding (%s): use a new id, or keep its summary" % (item["id"], (earlier or {}).get("summary")))
            if earlier is not None and earlier["severity"] == "important" and item["severity"] != "important":
                need(text(item.get("reason")), "%s: lowered to minor without a reason" % item["id"])
            findings[item["id"]] = item
    return findings


def closing_step(root: Path, slug: str, records: List[Dict[str, Any]]) -> Optional[str]:
    """The review step, once its latest report is PASS: the review is then history, unless the step runs again.

    The report names the plan of the last round, or a later revision that kept the step.
    """
    stepped = [record["plan"] for record in records if record["plan"]["step"] is not None]
    if not stepped:
        return None
    step, revision = stepped[-1]["step"], int(load_json(root / stepped[-1]["path"])["revision"])
    marker = read_marker(root, slug)
    if marker is not None and marker["step_id"] == step:
        return None
    reports = []
    for path in task_dir(root, slug).glob("report.*.json"):
        match = REPORT_RE.fullmatch(path.name)
        report = load_json(path)
        if match is not None and report["payload"]["step_id"] == step and plan_revision(root, report, path.name) >= revision:
            reports.append((int(match.group(1)), report["payload"]["status"]))
    return step if reports and max(reports)[1] == "PASS" else None


def accepted_by(acceptance: Any) -> Optional[str]:
    if isinstance(acceptance, dict) and text(acceptance.get("accepted_by")) and text(acceptance.get("statement")):
        return acceptance["accepted_by"]
    return None


# --------------------------------------------------------------------------- commands

def present_work(root: Path, slug: str, records: List[Dict[str, Any]], problems: List[str], notes: List[str]) -> List[str]:
    target = last_value(records, lambda record: record["target"])
    if has_git(root):
        if target is None:
            problems.append("the project is in git now: the next round needs `start --base`")
            return []
        return work_from_git(root, target)
    need(target is None, "this review compares with %s and git is not available here" % target)
    since = min(record["plan"]["from_revision"] for record in records)
    need(since <= approved_plans(root, slug)[-1][0], "from_revision %d: the task has no such approved plan revision" % since)
    notes.append("no git: only the paths named by the step reports were required")
    if since > 1:
        notes.append("only the work since plan revision %d was required" % since)
    return work_from_reports(root, slug, since)


def is_review_step(root: Path, marker: Dict[str, Any]) -> bool:
    """Whether the active step has this checker among its criteria."""
    plan = load_json(root / marker["plan_path"])
    wanted = {name for step in plan["payload"]["steps"] if step["id"] == marker["step_id"] for name in step["acceptance_refs"]}
    return any(item["id"] in wanted and Path(__file__).name in item["verification"]["instruction"] for item in plan["acceptance_criteria"])


def start(root: Path, slug: str, folder: Path, from_revision: int, base: Optional[str]) -> Path:
    records = load_rounds(root, slug, folder)
    plans = approved_plans(root, slug)
    plan, step = plans[-1][1].relative_to(root).as_posix(), None
    marker = read_marker(root, slug)
    if marker is not None:
        plan, step = marker["plan_path"], marker["step_id"]
        earlier = last_value(records, lambda record: record["plan"]["step"])
        if step != earlier and closing_step(root, slug, records) is not None:
            step = None  # a later step, such as the integration, adds a round to a closed review
        else:
            need(is_review_step(root, marker), "the active step %s is not a review step: no criterion of it runs this checker" % step)
        need(step is None or earlier in (None, step), "this folder holds the review of step %s; name another one with --dir" % earlier)
    if records:
        from_revision = min(record["plan"]["from_revision"] for record in records)
    need(1 <= from_revision <= plans[-1][0], "--from-revision: the task has no approved plan revision %d" % from_revision)

    target = last_value(records, lambda record: record["target"])
    common = head = None
    if has_git(root):
        need(base is not None or target is not None, "name the branch this work goes into (or the commit it started from) with --base")
        if base is not None:
            named = stored_target(root, base)
            need(target in (None, named), "this review compares with %s; another base needs another folder (--dir)" % target)
            target = named
        common, head = merge_base(root, target), commit_id(root, "HEAD")  # type: ignore[arg-type]
        work = work_from_git(root, target)  # type: ignore[arg-type]
    else:
        need(base is None and target is None, "--base and the earlier rounds need git, which is not available here")
        work = work_from_reports(root, slug, from_revision)

    files, excluded = replay(records)
    present = {path: digest(root, path) for path in work if path not in excluded}
    def settled(path: str) -> bool:
        item = files.get(path)
        return item is not None and item["sha256"] == present[path] and (
            item.get("reviewed", True) or accepted_by(item["acceptance"]) is not None)

    listed = [path for path, found in present.items() if found != FOLDER and not settled(path)]
    number = len(records) + 1
    record = {
        "record_version": RECORD_VERSION, "task_id": slug, "round": number, "created_at": utc_now(),
        "plan": {"path": plan, "step": step, "from_revision": from_revision},
        "target": target, "base": common, "head": head,
        "reviewer": {"kind": "<FILL: tool, agent or human>", "name": "<FILL: who or what reviewed>"},
        "compared": "<FILL: what was read, for example the two commits>",
        "limits": [],
        "files": [{"path": path, "sha256": present[path]} for path in listed],
        "excluded": [
            {"path": path, "reason": "<FILL: a folder (submodule?) cannot be digested>"} for path, found in present.items() if found == FOLDER],
        "findings": [item for item in last_status(records).values() if item["status"] == "open"],
        "acceptance": None,
    }
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / ("review.r%d.json" % number)
    dump_json(destination, record)
    return destination


def check(root: Path, slug: str, folder: Path, still_open: bool = False) -> Dict[str, List[str]]:
    result: Dict[str, List[str]] = {"problems": [], "reservations": [], "notes": []}
    problems, reservations, notes = result["problems"], result["reservations"], result["notes"]
    records = load_rounds(root, slug, folder)
    if not records:
        problems.append("no review is recorded in %s" % folder.relative_to(root).as_posix())
        return result
    files, excluded = replay(records)
    for record in records:
        notes.extend("limit of round %d: %s" % (record["round"], item) for item in record.get("limits", []))

    closed = None if still_open else closing_step(root, slug, records)
    if closed is not None:
        notes.append("closed by the report of step %s: later changes are not considered (--open considers them)" % closed)
        work = sorted(set(files) | set(excluded))
    else:
        work = present_work(root, slug, records, problems, notes)
        if last_value(records, lambda record: record["plan"]["step"]) is None:
            notes.append("no round was started in the review step: this review never closes, and later changes will make it fail")
        pending = uncommitted(root) if has_git(root) else []
        if still_open:
            problems.extend("%s is not committed: the commit to integrate does not hold its present content" % path for path in pending)
        elif pending:
            notes.append("not committed yet: %s" % ", ".join(pending))
    if not work and not problems:
        problems.append("there is no work to review: nothing differs from the base, or no step report names a path")
    for path in work:
        item = files.get(path)
        if item is None:
            if path in excluded:
                notes.append("not reviewed: %s (%s)" % (path, excluded[path]))
            else:
                problems.append("%s was changed by the task and not reviewed" % path)
        elif closed is None and digest(root, path) != item["sha256"]:
            problems.append("%s changed after its last review" % path)
        elif item.get("reviewed", True) is False:
            person = accepted_by(item["acceptance"])
            if person is None:
                problems.append("%s was not reviewed in its last form and no named person accepted it" % path)
            else:
                reservations.append("%s was not reviewed in its last form, accepted by %s" % (path, person))
    if work and all(path in excluded for path in work):
        person = accepted_by(records[-1].get("acceptance"))
        if person is None:
            problems.append("every changed path is excluded: nothing was reviewed and no named person accepted it")
        else:
            reservations.append("every changed path is excluded: nothing was reviewed, accepted by %s" % person)

    for name, item in last_status(records).items():
        status, title = item["status"], "%s (%s)" % (name, item["summary"])
        if status == "fixed" and not text(item.get("check")):
            problems.append("%s is fixed without naming the check that proves it" % title)
        elif status in ("rejected", "accepted") and not text(item.get("reason")):
            problems.append("%s is %s without a reason" % (title, status))
        elif item["severity"] != "important":
            if status in ("open", "accepted"):
                notes.append("minor, %s: %s" % (status, title))
        elif status == "open":
            problems.append("%s is important and open" % title)
        elif status == "accepted":
            if text(item.get("accepted_by")):
                reservations.append("%s is important and accepted by %s" % (title, item["accepted_by"]))
            else:
                problems.append("%s is important and accepted without naming who accepted it" % title)
    return result


def render(result: Dict[str, List[str]]) -> str:
    verdict = "FAIL" if result["problems"] else "PASS_WITH_RESERVATIONS" if result["reservations"] else "PASS"
    lines = ["REVIEW: " + verdict]
    for key, label in (("problems", "PROBLEM"), ("reservations", "RESERVATION"), ("notes", "NOTE")):
        lines.extend("  %s: %s" % (label, item) for item in result[key])
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Record and check the independent review of a task.")
    parser.add_argument("command", choices=("start", "check"), help="start: write the next round's skeleton; check: give the verdict")
    parser.add_argument("slug", help="task folder under WORKFLOW_HANDOFFS")
    parser.add_argument("--root", type=Path, help="project root (default: found from the current folder)")
    parser.add_argument("--dir", default="review", help="folder of the rounds inside the task folder (default: review)")
    parser.add_argument("--from-revision", type=int, default=1, help="start, without git: first plan revision whose work is reviewed (default: 1)")
    parser.add_argument("--base", help="start, with git: the branch this work goes into, or the commit it started from")
    parser.add_argument("--open", action="store_true", help="check: consider later changes although the review step has a PASS report")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        root = (args.root or find_project_root()).resolve()
        folder = review_dir(root, args.slug, args.dir)
        need(task_dir(root, args.slug).is_dir(), "task folder not found: %s" % args.slug)
        if args.command == "start":
            used = sorted(last_status(load_rounds(root, args.slug, folder)))
            print("Created %s" % start(root, args.slug, folder, args.from_revision, args.base).relative_to(root).as_posix())
            if used:
                print("Finding ids in use: %s" % ", ".join(used))
            return 0
        result = check(root, args.slug, folder, args.open)
    except (Blocked, WfError) as error:
        print("REVIEW: BLOCKED\n  %s" % error, file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, OSError) as error:
        print("REVIEW: BLOCKED\n  malformed or unreadable input (%s: %s)" % (type(error).__name__, error), file=sys.stderr)
        return 2
    print(render(result))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
