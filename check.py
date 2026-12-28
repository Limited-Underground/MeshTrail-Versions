"""Refuses a change that touches another project's entry, goes backwards or breaks a link between projects.

check.py --base <git ref> [--source]
--source also reads the reported commit from GitHub and compares it with the entry (public repositories).
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import facts

ROOT = Path(__file__).resolve().parent
# The two sides of each link.
SIDES = {"phone": ({"app", "pc-tool", "windows-app"}, {"firmware", "gateway"}), "gateway_link": ({"gateway"}, {"server"})}
RADIO = ("firmware", "gateway")


def number(version):
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version or "")
    return tuple(map(int, match.groups())) if match else None


# Kept free for later use. Any text is allowed and nothing is checked.
SPARE = ("extra_1",)
# Goes up when a field is added to or taken from every entry. Only then may all
# entries change together, and nothing in FACTS may.
FORMAT = 2
FACTS = ("project", "board", "version", "source", "build", "date", "links", "features", "confirms")
# What kind of build it is. The label is written after the number; a release has none.
STATUS = {"dev": "-dev", "test": "-test", "demo": "-demo", "release": ""}


def confirmed(entry, what, value):
    return value in entry.get("confirms", {}).get(what, [])


def only_new_format(before, after):
    return set(before) == set(after) and all(
        after[k].get("format", 1) > before[k].get("format", 1)
        and all(after[k].get(f) == before[k].get(f) for f in FACTS) for k in after)


def compare(before, after):
    """What is wrong with `after` (all entries, by project) as a change from `before`."""
    problems = []
    changed = [p for p in sorted(set(before) | set(after)) if before.get(p) != after.get(p)]
    owners = {facts.KEYS.get(k, (k,))[0] for k in changed}
    if len(owners) > 1 and before and not only_new_format(before, after):
        problems.append(f"only one project may change at a time, not {', '.join(sorted(owners))}")
    for project in changed:
        old, new = before.get(project), after.get(project)
        if new is None:
            problems.append(f"{project}: its entry was removed")
            continue
        kind = new["project"]
        if facts.KEYS.get(project) != (kind, new.get("board")):
            problems.append(f"{project}: unknown project or board, or wrong file name")
        if new["version"] is not None and number(new["version"]) is None:
            problems.append(f"{project}: version {new['version']} is not like 1.0.0")
        if new.get("format") != FORMAT:
            problems.append(f"{project}: written in another format, use the current report.py")
        if new.get("status") not in STATUS:
            problems.append(f"{project}: status must be one of {', '.join(STATUS)}, not {new.get('status')}")
        if new.get("status") == "release" and new["version"] is None:
            problems.append(f"{project}: a release needs a version number")
        if old:
            if old["version"] and (number(new["version"]) or (-1,)) < number(old["version"]):
                problems.append(f"{project}: version goes back from {old['version']} to {new['version']}")
            older = [k for k, v in new["links"].items() if v.get("oldest", 0) > old["links"].get(k, {}).get("oldest", 0)]
            was, now = number(old["version"]), number(new["version"])
            if older and was and now and now[0] <= was[0]:
                problems.append(f"{project}: {older[0]} drops an older partner, so the major number must go up")
            if datetime.fromisoformat(new["date"]) < datetime.fromisoformat(old["date"]):
                problems.append(f"{project}: this build is older than the one already reported")
            for bit, name in old.get("features", {}).items():
                if new.get("features", {}).get(bit) != name and kind in RADIO:
                    users = [p for p in ("app", "windows-app") if bit in after.get(p, {}).get("features", {})]
                    if users:
                        problems.append(f"{project}: feature {bit} ({name}) is gone or changed, but {users[0]} uses it")
    for link, (left, right) in SIDES.items():
        for a in sorted(k for k in after if after[k]["project"] in left):
            for b in sorted(k for k in after if after[k]["project"] in right):
                x, y = after[a]["links"].get(link), after[b]["links"].get(link)
                if not x or not y:
                    problems.append(f"{link}: {a if not x else b} does not say what it speaks")
                    continue
                for me, my, other, their in ((a, x, b, y), (b, y, a, x)):
                    if my["speaks"] < their["oldest"]:
                        problems.append(f"{link}: {other} no longer works with {me} (needs {their['oldest']}, "
                                        f"{me} speaks {my['speaks']}). Update {me} first")
    # Boards take a radio message only in the exact version they know. Every other
    # board has the same version, or confirms the new one in its own entry first.
    boards = sorted(k for k in after if after[k]["project"] in RADIO)
    for me, other in ((a, b) for a in boards for b in boards if a != b and a in changed):
        mine, theirs = after[me]["links"]["radio"], after[other]["links"]["radio"]
        for family in sorted(set(mine) | set(theirs)):
            if mine.get(family) != theirs.get(family) and not confirmed(after[other], f"radio.{family}", mine.get(family)):
                problems.append(f"radio: {me} has {family} {mine.get(family)}, {other} has {theirs.get(family)}. "
                                f"{other} must confirm it first")
    return problems


def entries_at(ref):
    if ref is None:
        return {p.stem: json.loads(p.read_text("utf-8")) for p in sorted((ROOT / "projects").glob("*.json"))}
    names = facts.git(ROOT, "ls-tree", "--name-only", ref, "projects/").split()
    return {Path(n).stem: json.loads(facts.git(ROOT, "show", f"{ref}:{n}")) for n in names}


def source_problems(entry):
    repo = entry["source"].split("/")[1]
    if repo in facts.PRIVATE:
        print(f"note: {entry['project']} is a private project, its entry was not compared with the source")
        return []
    if entry["source"] != f"Limited-Underground/{facts.REPOS[entry['project']]}" or not re.fullmatch("[0-9a-f]{40}", entry["build"]):
        return [f"{entry['project']}: wrong source or build"]
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["git", "init", "-q", folder], check=True)
        subprocess.run(["git", "-C", folder, "fetch", "-q", "--depth", "1",
                        f"https://github.com/{entry['source']}", entry["build"]], check=True)
        real = facts.read(entry["project"], folder, entry["build"], entry.get("board"))
    said = {k: v for k, v in entry.items() if k not in ("confirms", "status", "format", *SPARE)}
    real["date"] = said["date"] if datetime.fromisoformat(real["date"]) == datetime.fromisoformat(said["date"]) else real["date"]
    return [f"{facts.key(entry['project'], entry.get('board'))}: {k} does not match the source code" for k in sorted(set(real) | set(said)) if real.get(k) != said.get(k)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base")
    parser.add_argument("--source", action="store_true")
    args = parser.parse_args()
    before, after = entries_at(args.base) if args.base else {}, entries_at(None)
    problems = compare(before, after)
    if args.source:
        for project, entry in after.items():
            if before.get(project) != entry:
                problems += source_problems(entry)
    for problem in problems:
        print("REFUSED", problem)
    if not problems:
        print("ok: every MeshTrail project still works with the others, as far as they report")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
