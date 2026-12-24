"""Freeze the home presence v1 shared cases into complete client test vectors.

Each case carries the full facts and the frame the platform-neutral reference
(app/services/home_presence.py) produces, plus the catalog the client must
carry. Android's JVM tests read the copy under android/app/src/test/resources;
a future iPhone adapter reads the same file. No settings, network or database.

    python -m scripts.export_home_presence_goldens --write
    python -m scripts.export_home_presence_goldens --check
"""
import argparse
import json
from pathlib import Path

from datetime import date

from app.services.home_presence import DAY_PATH, PresenceFacts, catalog_json, pick, project, roll

ROOT = Path(__file__).resolve().parents[1]
# Installs x days for the one-day no-repeat rule: the client must reproduce
# every look index along the clock path, not only the shared cases.
DAY_PATH_SAMPLES = 64
SOURCE = Path("tests/fixtures/home_presence_v1.json")
TARGET = Path("android/app/src/test/resources/home_presence_v1.json")


def output(root=ROOT):
    source = json.loads((root / SOURCE).read_text(encoding="utf-8"))
    rows = []
    for case in source["cases"]:
        facts = source["base"] | case["changes"]
        rows.append({"name": case["name"], "facts": facts, "frame": project(PresenceFacts.from_json(facts))})
    # The last answer carried over the learner's midnight without a network.
    rolls = []
    for case in source["rolls"]:
        facts = source["base"] | case["changes"]
        later = roll(PresenceFacts.from_json(facts), date.fromisoformat(case["to"]), case["minute"],
                     resting=case.get("resting", False))
        rolls.append({key: case[key] for key in ("name", "to", "minute")}
                     | {"resting": case.get("resting", False), "facts": facts, "frame": project(later)})
    return json.dumps({"version": source["version"], "source": str(SOURCE), "catalog": catalog_json(),
                       "cases": rows, "rolls": rolls, "day_path": day_path()}, ensure_ascii=False, indent=2) + "\n"


def day_path():
    rows = []
    for n in range(DAY_PATH_SAMPLES):
        key = "00000000-0000-4000-8000-%012d" % (n * 7919)
        day = date.fromordinal(date(2026, 1, 1).toordinal() + n * 37 % 365)
        rows.append({"key": key, "local_date": day.isoformat(),
                     "picks": {state: pick(key, day, state) for state in DAY_PATH}})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target, data = ROOT / TARGET, output()
    if args.write:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data, encoding="utf-8")
    elif not target.is_file() or target.read_text(encoding="utf-8") != data:
        raise SystemExit("Stale home presence goldens; run python -m scripts.export_home_presence_goldens --write")
    print(f"Home presence goldens: {len(json.loads(data)['cases'])} cases, " + ("written" if args.write else "current"))
