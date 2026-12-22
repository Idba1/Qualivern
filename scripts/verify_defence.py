"""Check one local rehearsal or the curated synthetic screenshots in the defence report."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CURATED = """projects-1440 appearance-1440 requirement-new-360 approved-1440 generated-1440
validation-1440 case-review-1440 trace-1440 defect-draft-1440 run-finished-1440
impact-detail-1440 regression-scope-1440 request-draft-360 worker-evidence-1440
locator-review-1440 verification-1440 release-evidence-1440 release-evidence-360
local-summary-1440 summary-1440""".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(directory, curated=False):
    proof = json.loads((directory / "acceptance.json").read_bytes())
    require(proof["synthetic"] is True and proof["humanReview"] is False, "Wrong evidence scope")
    require(proof["apiRestart"] and proof["separateDbSession"], "Missing persistence check")
    require(proof["snapshots"] == 3 and proof["acceptedLocalExports"] == 1, "Report mismatch")
    if curated:
        require(proof["dirty"] is False, "Published evidence requires a clean checkout")
    raw = (directory / "viewports.json").read_bytes()
    require(sha256(raw).hexdigest() == proof["viewportsSha256"], "Viewport receipt changed")
    data = json.loads(raw)
    facts = data["readiness"]
    require(facts["score"] is None and facts["decision"] == "withheld"
            and facts["permissions"] == {"canDecide": False, "canOverride": False}, "Unexpected authority")
    rows, sizes = data["screens"], {}
    for row in rows:
        name, width = row["screen"], row["width"]
        require(re.fullmatch("[a-z0-9-]+", name) and type(width) is int, "Unexpected screenshot name")
        require(row["scrollWidth"] <= width, "Page overflow")
        if width == 768:
            require(row["doubleTextScrollWidth"] <= width, "Text overflow")
        sizes.setdefault(name, set()).add(width)
    require(len(sizes) == 38 and all({320, 360, 768, 1366, 1920} <= s for s in sizes.values()),
            "Screen or width coverage changed")
    names = {f"{name}-{width}.png" for name in sizes for width in sizes[name]}
    hashes = proof["screenshotsSha256"]
    require(len(names) == len(rows) and set(hashes) == names, "Image index mismatch")
    selected = {name + ".png" for name in CURATED} if curated else names
    for name in selected:
        require(sha256((directory / name).read_bytes()).hexdigest() == hashes[name], f"Changed image {name}")
    expected = {"api": "passed", "web": "passed", "headers": "passed", "web-moved": "failed",
                "web-verify": "passed"}
    jobs = proof["attempts"]
    require(len(jobs) == len(expected) and {j["profile"]: j["outcome"] for j in jobs} == expected,
            "Unmatched attempt")
    for job in jobs:
        times = [datetime.fromisoformat(job[key]) for key in ("queued", "started", "finished")]
        require(times == sorted(times), "Attempt timing out of order")
    print(f"{proof['revision'][:7]} dirty={proof['dirty']} | {len(sizes)} screens | {len(rows)} samples | "
          f"{len(selected)} images checked | five attempts | decision withheld")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--curated", action="store_true", help="check the retained report subset")
    args = parser.parse_args()
    verify(ROOT / ("docs/defence/evidence" if args.curated else ".local/evidence"), args.curated)
