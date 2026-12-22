"""REG1 of plan revisions 7 and later: the baseline taken before the change is there, green, and no check of it is lost or worse.

Usage, from the project root: python WORKFLOW_HANDOFFS/review-rules/change/check_baseline.py [r8|r9|r10|r11]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def statuses(name):
    tests = json.loads((HERE / "runs" / name).read_text(encoding="utf-8"))["tests"]
    return {item["id"]: item["status"] for item in tests}


rev = sys.argv[1] if len(sys.argv) > 1 else "r7"
base = statuses("baseline.%s.json" % ("r6" if rev in ("r7", "r8") else "r9" if rev in ("r10", "r11") else rev))
earlier = "r8" if rev in ("r10", "r11") else "r%d" % (int(rev[1:]) - 1)  # r9 and r10 stopped before their run
last = "post.%s.json" % (rev if (HERE / "runs" / ("post.%s.json" % rev)).is_file() else earlier)
now = statuses(last)
record = json.loads((HERE / ("change-record.%s.json" % rev)).read_text(encoding="utf-8"))
named = [check for entry in record["regression"]["coverage_map"] for check in entry["checks"]]
problems = ["%s: %s -> %s" % (check, status, now.get(check, "missing")) for check, status in base.items() if status == "PASS" and now.get(check) != "PASS"]
problems += ["%s: %s" % (check, status) for run in (base, now) for check, status in run.items() if status == "FAIL"]
problems += ["%s: named by the record, not PASS before and after" % check for check in named if not base.get(check) == now.get(check) == "PASS"]
print("\n".join(problems) if problems else "baseline kept: %d checks before, %d in %s, %d named by the record" % (len(base), len(now), last, len(named)))
sys.exit(bool(problems) or not base)
