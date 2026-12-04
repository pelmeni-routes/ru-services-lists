import argparse
import sys
from pathlib import Path

from rulists import build, changelog, fetch, lint, verify


def main():
    p = argparse.ArgumentParser(prog="rulists")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("lint", help="check data/ and snapshot/")
    pl.add_argument("--deny-file", type=Path, help="lines (address, CIDR or word) that must not appear in tracked files")
    pf = sub.add_parser("fetch", help="update snapshot/prefixes.json from RIPEstat")
    pf.add_argument("--allow-change", action="store_true", help="accept growth or drop of the set over 20 %%")
    pb = sub.add_parser("build", help="write all output files from data/ and snapshot/")
    pb.add_argument("--out", type=Path, required=True)
    pv = sub.add_parser("verify", help="check a build: manifest sha256, binary files read back")
    pv.add_argument("dir", type=Path)
    pv.add_argument("--require-signature", action="store_true", help="fail when manifest.json.sig is missing")
    pc = sub.add_parser("changelog", help="markdown diff of two builds; OLD may be missing")
    pc.add_argument("old", type=Path)
    pc.add_argument("new", type=Path)
    a = p.parse_args()
    if a.cmd == "lint":
        errors = lint.lint(Path.cwd(), a.deny_file)
        for e in errors:
            print(e)
        sys.exit(1 if errors else 0)
    if a.cmd == "fetch":
        sys.exit(fetch.fetch(Path.cwd(), allow_change=a.allow_change))
    if a.cmd == "build":
        build.build(Path.cwd(), a.out)
    if a.cmd == "verify":
        errors = verify.verify(a.dir, require_signature=a.require_signature)
        for e in errors:
            print(e)
        sys.exit(1 if errors else 0)
    if a.cmd == "changelog":
        print(changelog.changelog(a.old, a.new), end="")


main()
