"""Reads what a MeshTrail project says about itself from its own source code, at one commit."""
import json
import re
import subprocess

REPOS = {
    "app": "Trail", "pc-tool": "Trail", "firmware": "Trail", "gateway": "Trail",
    "windows-app": "Trail", "server": "Trail-Server", "loader": "Firmware-Loader",
}
# Each board has its own entry, also when two boards have the same version.
BOARDS = {
    "firmware": ("heltec-v4.2", "heltec-v4.3"),
    "gateway": ("heltec-v4.2", "heltec-v4.3", "thinknode-g3"),
}
NUMBERS = "versions.json"  # in Trail: the only place these numbers are set
TARGET = "firmware/targets/heltec_v4_bench/CMakeLists.txt"
PRIVATE = {"Trail-Server"}  # GitHub cannot check these entries against the source
COMPANION = "firmware/components/companion/include/opentrail/companion_compatibility.hpp"
AIR = "firmware/components/protocol/include/opentrail/air_frame_version.hpp"
CSHARP = "windows/src/MeshTrail.Core/Protocol/Compatibility.cs"
KOTLIN = "android/protocol/src/main/kotlin/io/github/nbjelanovic/otprotocol/CompanionCompatibility.kt"


def git(repo, *args):
    run = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    if run.returncode:
        raise SystemExit(f"git {' '.join(args)}: {run.stderr.strip()}")
    return run.stdout


def one(pattern, text, what):
    found = re.findall(pattern, text, re.M)
    if len(found) != 1:
        raise SystemExit(f"{what}: expected one match in the source, found {len(found)}")
    return found[0]


def number(pattern, text, what):
    return int(one(pattern, text, what))


def key(project, board=None):
    return f"{project}-{board}" if board else project


KEYS = {key(p, b): (p, b) for p in REPOS for b in BOARDS.get(p, (None,))}


def read(project, repo, ref, board=None):
    commit = git(repo, "rev-parse", f"{ref}^{{commit}}").strip()
    show = lambda path: git(repo, "show", f"{commit}:{path}")
    links, features, version = {}, None, None

    if board:
        known = one(r"set_property\(CACHE OPENTRAIL_BOARD PROPERTY STRINGS ([^)]+)\)", show(TARGET), "board list").split()
        if board.replace("-", "_").replace(".", "_") not in known:
            raise SystemExit(f"{board}: the firmware cannot be built for this board")
    if project in ("firmware", "gateway"):
        source = show(COMPANION)
        links["phone"] = {
            "speaks": number(r"\bkProtocolStep = (\d+);", source, "protocol step"),
            "oldest": number(r"\bkOldestAppStep = (\d+);", source, "oldest app step"),
        }
        body = one(r"(?s)enum class Feature : std::uint8_t \{(.*?)\n\};", source, "feature list")
        features = {n: name for name, n in re.findall(r"^\s*(\w+) = (\d+),", body, re.M)}
        links["radio"] = {
            re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower(): int(value)
            for name, value in re.findall(r"constexpr std::uint8_t k(\w+)Version = (\d+);", show(AIR))
        }
        if not features or not links["radio"]:
            raise SystemExit("no features or radio versions found")
    if project in ("firmware", "gateway"):
        version = json.loads(show(NUMBERS))[project][board.replace("-", "_").replace(".", "_")]
    if project == "gateway":
        said = one(r'"protocol\\":\\"dev-(\d+)\\"',
                   show("firmware/components/gateway/src/gateway_link_dev0.cpp"), "gateway link")
        links["gateway_link"] = {"speaks": int(said), "oldest": 0}
    if project == "app":
        source = show(KOTLIN)
        links["phone"] = {
            "speaks": number(r"const val APP_STEP = (\d+)", source, "app step"),
            "oldest": number(r"const val OLDEST_DEVICE_STEP = (\d+)", source, "oldest device step"),
        }
        listed = re.findall(r"^    ([A-Z_]+)\((\d+)\),", source.split("enum class CompanionCompatibilityStatus")[0], re.M)
        features = {n: name.lower() for name, n in listed}
        if not features:
            raise SystemExit("no app features found")
        version = one(r'^\s*versionName = "([^"]+)"', show("android/app/build.gradle.kts"), "app version")
    if project == "pc-tool":
        version = json.loads(show(NUMBERS))["pc_tool"]
        source = show("tools/pc_member/codec.py")
        links["phone"] = {
            "speaks": number(r"^APP_STEP = (\d+)", source, "tool step"),
            "oldest": number(r"^OLDEST_DEVICE_STEP = (\d+)", source, "oldest device step"),
        }
    if project == "windows-app":
        version = json.loads(show(NUMBERS))["windows_app"]
        source = show(CSHARP)
        links["phone"] = {
            "speaks": number(r"const ushort AppStep = (\d+);", source, "app step"),
            "oldest": number(r"const ushort OldestDeviceStep = (\d+);", source, "oldest device step"),
        }
        body = one(r"(?s)enum Feature\s*\{(.*?)\n    \}", source, "feature list")
        features = {n: re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
                    for name, n in re.findall(r"^\s*(\w+) = (\d+),", body, re.M)}
        if not features:
            raise SystemExit("no app features found")
    if project == "server":
        said = re.findall(r'public const string \w*Protocol = "dev-(\d+)"',
                          show("server/TrailServer.Api/GatewayLink/GatewayLinkHub.cs"))
        if not said:
            raise SystemExit("no gateway link version found")
        version = json.loads(show("server/TrailServer.Api/wwwroot/version.json"))["version"]
        links["gateway_link"] = {"speaks": max(map(int, said)), "oldest": min(map(int, said))}
    if project == "loader":
        version = one(r"<Version>([^<]+)</Version>", show("Directory.Build.props"), "Loader version")

    entry = {
        "project": project,
        "version": version,  # null: this project has no version number yet
        "source": f"Limited-Underground/{REPOS[project]}",
        "build": commit,
        "date": git(repo, "show", "-s", "--format=%cI", commit).strip(),
        "links": links,
    }
    if board:
        entry["board"] = board
    if features is not None:
        entry["features"] = features
    return entry
