"""Independent review checker.

``start`` writes the skeleton of the next review round of a task; ``check`` decides, from the persisted rounds
only, whether the delivered work was reviewed, its important findings are settled and nothing changed since.
It only reads (files and git), and it does not prove that the review was good or that a named person is real.
Standard library only; Python >= 3.9.

Exit codes: 0 passed (possibly with reservations), 1 failed, 2 blocked (missing, unreadable or malformed input).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-workflow"))

from wflib.common import (  # noqa: E402
    WORKFLOW_DIR, WfError, dump_json, find_project_root, load_json, normalized_sha256_bytes, parse_ts, run_git, sha256_bytes,
    task_dir, utc_now,
)
from wflib.scf_baseline import compute_changed_paths, read_marker  # noqa: E402

RECORD_VERSION = "1.0"
REVIEWER_KINDS = ("tool", "agent", "human")
SEVERITIES = ("important", "minor")
STATUSES = ("open", "fixed", "rejected", "accepted")
ROUND_RE = re.compile(r"review\.r([1-9]\d*)\.json")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
PLACEHOLDER = "<FILL"


class Blocked(Exception):
    """Input that cannot be judged: exit code 2, never a failed review."""


# --------------------------------------------------------------------------- reading

def text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and PLACEHOLDER not in value


def need(condition: bool, message: str) -> None:
    if not condition:
        raise Blocked(message)


def project_path(value: Any, label: str) -> str:
    """A normalized path inside the project, as reports write it (forward slashes, relative)."""
    need(text(value) and "\\" not in value, "%s: invalid path %r" % (label, value))
    parts = PurePosixPath(value).parts
    need(bool(parts) and not value.startswith("/") and ":" not in parts[0] and ".." not in parts,
         "%s: path outside the project: %s" % (label, value))
    return "/".join(parts)


def digest(root: Path, rel: str) -> Optional[str]:
    """SHA-256 of a file, None when it does not exist. Line endings of text are folded: a checkout may change them."""
    path = root / rel
    if not path.is_file():
        need(not path.exists(), "%s is not a regular file" % rel)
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


def load_round(root: Path, path: Path, number: int, slug: str) -> Dict[str, Any]:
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
    need(isinstance(plan.get("from_revision"), int) and plan["from_revision"] >= 1, "%s: plan.from_revision must be a number from 1" % label)
    need("base" in record and (record["base"] is None or (isinstance(record["base"], str) and COMMIT_RE.fullmatch(record["base"]) is not None)),
         "%s: base must be a full commit id, or null without git" % label)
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


def commit_id(root: Path, reference: str) -> Optional[str]:
    """The full id of a commit, None when git does not know it."""
    if reference.startswith("-"):
        return None
    result = run_git(root, "rev-parse", "--verify", "--quiet", reference + "^{commit}")
    return result[1].strip() if result is not None and result[0] == 0 else None


def delivered_paths(root: Path, slug: str, from_revision: int, base: Optional[str]) -> List[str]:
    """What had to be reviewed: every path that a step changed since a plan revision (whatever its outcome: the
    edits of a failed step stay in the project), that the active step changes, and that differs from ``base``.

    The base finds what the reports miss, above all files committed while a step was active.
    """
    folder = task_dir(root, slug)
    paths = set()
    for path in sorted(folder.glob("report.*.json")):
        report = load_json(path)
        if plan_revision(root, report, path.name) >= from_revision:
            paths.update(project_path(item, path.name) for item in report["payload"]["changed_paths"])
    marker = read_marker(root, slug)
    if marker is not None:
        paths.update(project_path(item, "active step") for item in compute_changed_paths(root, marker))
    paths = {item for item in paths if not item.startswith("%s/%s/" % (WORKFLOW_DIR, slug))}
    if base is not None:
        need(commit_id(root, base) == base, "the base commit %s is not in this repository; fetch it or name another one with `start --base`" % base)
        result = run_git(root, "diff", "--name-only", "--relative", "--no-renames", "-z", base, "--", timeout=120)
        need(result is not None and result[0] == 0, "git cannot compare the project with the base commit %s" % base)
        paths.update(item for item in result[1].split("\0") if item and not item.startswith(WORKFLOW_DIR + "/"))  # type: ignore[index]
    return sorted(paths)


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


# --------------------------------------------------------------------------- commands

def start(root: Path, slug: str, folder: Path, from_revision: int, base: Optional[str]) -> Path:
    rounds = round_files(folder)
    plans = approved_plans(root, slug)
    records = [load_round(root, path, number, slug) for number, path in enumerate(rounds, 1)]
    if records:
        from_revision = min(record["plan"]["from_revision"] for record in records)
    need(1 <= from_revision <= plans[-1][0], "--from-revision: the task has no approved plan revision %d" % from_revision)
    if base is not None:
        commit = commit_id(root, base)
        need(commit is not None, "--base: git does not know the commit %s" % base)
    else:
        commit = records[-1]["base"] if records else commit_id(root, "HEAD")
    reviewed, excluded = replay(records)
    known = {path: item["sha256"] for path, item in reviewed.items()}
    findings = [item for item in last_status(records).values() if item["status"] == "open"]
    paths = (set(delivered_paths(root, slug, from_revision, commit)) | set(known)) - set(excluded)
    folders = sorted(path for path in paths if (root / path).is_dir())
    current = {path: digest(root, path) for path in sorted(paths.difference(folders))}
    number = len(rounds) + 1
    record = {
        "record_version": RECORD_VERSION, "task_id": slug, "round": number, "created_at": utc_now(),
        "plan": {"path": plans[-1][1].relative_to(root).as_posix(), "from_revision": from_revision},
        "base": commit,
        "reviewer": {"kind": "<FILL: tool, agent or human>", "name": "<FILL: who or what reviewed>"},
        "compared": "<FILL: what was read, for example the two commits>",
        "limits": [],
        "files": [{"path": path, "sha256": sha} for path, sha in current.items() if path not in known or known[path] != sha],
        "excluded": [{"path": path, "reason": "<FILL: a folder (submodule?) cannot be digested>"} for path in folders],
        "findings": findings,
        "acceptance": None,
    }
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("review.r%d.json" % number)
    dump_json(target, record)
    return target


def last_status(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Every finding as the last round that names it left it."""
    findings: Dict[str, Dict[str, Any]] = {}
    for record in records:
        for item in record.get("findings", []):
            earlier = findings.get(item["id"])
            if earlier is not None and earlier["severity"] == "important" and item["severity"] != "important":
                need(text(item.get("reason")), "%s: lowered to minor without a reason" % item["id"])
            findings[item["id"]] = item
    return findings


def check(root: Path, slug: str, folder: Path) -> Dict[str, List[str]]:
    result: Dict[str, List[str]] = {"problems": [], "reservations": [], "notes": []}
    problems, reservations, notes = result["problems"], result["reservations"], result["notes"]
    records = [load_round(root, path, number, slug) for number, path in enumerate(round_files(folder), 1)]
    if not records:
        problems.append("no review is recorded in %s" % folder.relative_to(root).as_posix())
        return result
    files, excluded = replay(records)
    for record in records:
        notes.extend("limit of round %d: %s" % (record["round"], item) for item in record.get("limits", []))
    for path, reason in sorted(excluded.items()):
        notes.append("not reviewed: %s (%s)" % (path, reason))
    since = min(record["plan"]["from_revision"] for record in records)
    need(since <= approved_plans(root, slug)[-1][0], "from_revision %d: the task has no such approved plan revision" % since)
    base = records[-1]["base"]
    if base is None:
        notes.append("no base commit: only the paths named by the step reports were required")
    elif any(record["base"] not in (None, base) for record in records):
        notes.append("the base commit changed between rounds: the last one, %s, was used" % base)
    if not files:
        problems.append("no file was reviewed")
    if since > 1:
        notes.append("only the work since plan revision %d was required" % since)

    for path in delivered_paths(root, slug, since, base):
        if path not in files and path not in excluded:
            problems.append("%s was changed by the task and not reviewed" % path)
    for path, item in sorted(files.items()):
        acceptance = item["acceptance"]
        if digest(root, path) != item["sha256"]:
            problems.append("%s changed after its last review" % path)
        elif item.get("reviewed", True):
            continue
        elif isinstance(acceptance, dict) and text(acceptance.get("accepted_by")) and text(acceptance.get("statement")):
            reservations.append("%s was not reviewed in its last form, accepted by %s" % (path, acceptance["accepted_by"]))
        else:
            problems.append("%s was not reviewed in its last form and no named person accepted it" % path)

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
    parser.add_argument("--from-revision", type=int, default=1, help="start: first plan revision whose work is reviewed (default: 1)")
    parser.add_argument("--base", help="start: commit or branch the work started from (default: the one of the earlier round, else HEAD)")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        root = (args.root or find_project_root()).resolve()
        folder = review_dir(root, args.slug, args.dir)
        need(task_dir(root, args.slug).is_dir(), "task folder not found: %s" % args.slug)
        if args.command == "start":
            print("Created %s" % start(root, args.slug, folder, args.from_revision, args.base).relative_to(root).as_posix())
            return 0
        result = check(root, args.slug, folder)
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
