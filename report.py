"""report.py <project> <its checkout> [--board heltec-v4.2] [--status test] [--ref origin/main] [--confirm radio.pairing=5]
Writes the project's own entry from its source code, then compares it with the others.
A project with boards has one entry per board; without --board all of them are written.
A new build is "dev" unless --status says otherwise; the same build keeps its status.
report.py --show prints what every project has now."""
import argparse
import json
import sys

import check
import facts


def show():
    print(f"{'Entry':22} {'Major':>5} {'Minor':>5} {'Patch':>5}  {'Build':8}  {'Date':10}  {'Status':8} {'Extra 1':10} Links")
    for name, e in check.entries_at(None).items():
        parts = "".join(f" {n:>5}" for n in check.number(e["version"]) or "---")
        links = ", ".join(f"{k} {v['speaks']}" for k, v in e["links"].items() if "speaks" in v)
        print(f"{name:22}{parts}  {e['build'][:8]}  {e['date'][:10]}  {e['status']:8} {e.get('extra_1') or '-':10} {links}")


def main():
    if sys.argv[1:] == ["--show"]:
        return show()
    parser = argparse.ArgumentParser()
    parser.add_argument("project", choices=facts.REPOS)
    parser.add_argument("checkout")
    parser.add_argument("--board", action="append")
    parser.add_argument("--status", choices=check.STATUS)
    parser.add_argument("--ref", default="origin/main")
    parser.add_argument("--confirm", action="append", default=[])
    args = parser.parse_args()
    before = check.entries_at(None)
    after = dict(before)
    for board in args.board or facts.BOARDS.get(args.project, (None,)):
        key = facts.key(args.project, board)
        if key not in facts.KEYS:
            parser.error(f"{args.project} has no board {board}")
        entry = facts.read(args.project, args.checkout, args.ref, board)
        confirms = before.get(key, {}).get("confirms", {})
        for item in args.confirm:
            what, value = item.split("=")
            confirms[what] = sorted({*confirms.get(what, []), int(value)})
        last = before.get(key, {})
        entry["format"] = check.FORMAT
        entry["status"] = args.status or (last.get("status") if last.get("build") == entry["build"] else None) or "dev"
        for name in check.SPARE:
            entry[name] = before.get(key, {}).get(name)
        if confirms:
            entry["confirms"] = confirms
        after[key] = entry
        path = check.ROOT / "projects" / f"{key}.json"
        path.write_text(json.dumps(entry, indent=2) + "\n", "utf-8", newline="\n")
        print(f"written: {key} at {entry['build'][:8]}")
    problems = check.compare(before, after)
    print("\n".join("REFUSED " + p for p in problems) or "ok: it still works with the others")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
