"""report.py <project> <its checkout> [--ref origin/main] [--confirm radio.pairing=5]
Writes the project's own entry from its source code, then compares it with the others.
report.py --show prints what every project has now."""
import argparse
import json
import sys

import check
import facts


def show():
    for name, e in check.entries_at(None).items():
        links = ", ".join(f"{k} {v['speaks']}" for k, v in e["links"].items() if "speaks" in v)
        print(f"{name:9} {e['version'] or 'no number yet':14} build {e['build'][:8]}  {e['date'][:10]}  {links}")


def main():
    if sys.argv[1:] == ["--show"]:
        return show()
    parser = argparse.ArgumentParser()
    parser.add_argument("project", choices=facts.REPOS)
    parser.add_argument("checkout")
    parser.add_argument("--ref", default="origin/main")
    parser.add_argument("--confirm", action="append", default=[])
    args = parser.parse_args()
    before = check.entries_at(None)
    entry = facts.read(args.project, args.checkout, args.ref)
    confirms = before.get(args.project, {}).get("confirms", {})
    for item in args.confirm:
        what, value = item.split("=")
        confirms[what] = sorted({*confirms.get(what, []), int(value)})
    if confirms:
        entry["confirms"] = confirms
    path = check.ROOT / "projects" / f"{args.project}.json"
    path.write_text(json.dumps(entry, indent=2) + "\n", "utf-8", newline="\n")
    problems = check.compare(before, {**before, args.project: entry})
    print("\n".join("REFUSED " + p for p in problems) or f"ok: {args.project} reported at {entry['build'][:8]}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
