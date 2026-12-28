# MeshTrail versions

The one place that says which version and build every MeshTrail project is at, and whether they still work together.

- `projects/` has one file each for `app`, `windows-app`, `pc-tool` (Windows test app), `server` and `loader`.
- `firmware` and `gateway` have one file per board, also when the versions are the same: Heltec V4.2, Heltec V4.3 and, as a gateway, ThinkNode G3.
- Each file is read from that project's own source code by a script. Nobody types it.
- The history of a file is the history of that project's builds.

## Report a build

After a change is merged in a project:

1. Pull this repository and make a branch.
2. `python report.py <project> <path to its checkout>` writes the project's own file and compares it with the others. For firmware and gateway it writes every board; `--board heltec-v4.2` writes only that one.
3. If it says `ok`, open a pull request. The same check runs there.

`python report.py --show` lists what every project has now.

Every build that reaches a project's `main` branch is reported, not only releases. Builds that exist only on one computer are not.

## Version numbers

`major.minor.patch`, for example `1.4.2`:

- **Major** goes up when other parts must be updated too.
- **Minor** goes up for something new that still works with the others.
- **Patch** goes up for a fix.

`status` says what kind of build it is. Only these four are accepted:

| Status | Written as | Meaning |
|---|---|---|
| `dev` | `1.4.2-dev` | being worked on |
| `test` | `1.4.2-test` | ready to try on real boards or by testers |
| `demo` | `1.4.2-demo` | for showing to people |
| `release` | `1.4.2` | released |

A new build starts as `dev`. `python report.py <project> <checkout> --status test` changes it.

`extra_1` in each file is kept free for later use. It is not checked.

## What is refused

- a change to more than one project (one project may change several of its boards)
- a version that goes back, or a build older than the one already reported
- support for an older partner dropped without a new major number
- a link that would stop working: phone and board, board and board, gateway and server
- a board feature taken away while the app still uses it
- an entry that does not match the project's source code (public repositories only)

If a change breaks a link, the other project goes first: it adds support and reports that. For a new radio message version the other boards change with it or confirm it in their own files first: `python report.py gateway <checkout> --confirm radio.pairing=5`.

## What it cannot see

It compares what the code declares. A mistake that breaks something without changing a declared version still has to be found by tests and on real boards.
