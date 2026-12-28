# MeshTrail versions

The one place that says which version and build every MeshTrail project is at, and whether they still work together.

- `projects/` has one file per project: `app`, `pc-tool` (Windows test app), `firmware`, `gateway`, `server`, `loader`.
- Each file is read from that project's own source code by a script. Nobody types it.
- The history of a file is the history of that project's builds.

## Report a build

After a change is merged in a project:

1. Pull this repository and make a branch.
2. `python report.py <project> <path to its checkout>` writes the project's own file and compares it with the others.
3. If it says `ok`, open a pull request. The same check runs there.

`python report.py --show` lists what every project has now.

## What is refused

- a change to more than one project's file
- a version that goes back, or a build older than the one already reported
- a link that would stop working: phone and board, board and board, gateway and server
- a board feature taken away while the app still uses it
- an entry that does not match the project's source code (public repositories only)

If a change breaks a link, the other project goes first: it adds support and reports that. For a new radio message version the other project confirms it in its own file: `python report.py gateway <checkout> --confirm radio.pairing=5`.

## What it cannot see

It compares what the code declares. A mistake that breaks something without changing a declared version still has to be found by tests and on real boards.
