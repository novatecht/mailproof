# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 NOVA TECHT MUHENDISLIK VE TICARET LIMITED SIRKETI
import argparse
import json
import mailbox
import sys
from collections import Counter

from . import __version__
from .manifest import record
from .store import Writer, read
from .verify import compare, lossless, summary


def manifest(spec):
    return [record(folder, raw, flags) for folder, raw, _msg, flags in read(spec)]


def copy(src, dst):
    """Copy messages not already in dst (so an interrupted run resumes). Returns count copied."""
    have = Counter((r["folder"], r["raw"]) for r in (manifest(dst) if _exists(dst) else []))
    w, n = Writer(dst), 0
    try:
        for folder, raw, msg, flags in read(src):
            k = (folder, record(folder, raw, flags)["raw"])
            if have[k]:
                have[k] -= 1
                continue
            w.add(folder, raw, msg)
            n += 1
    finally:
        w.close()
    return n


def _exists(spec):
    try:
        g = read(spec)
        next(g, None)
        g.close()
        return True
    except (SystemExit, mailbox.NoSuchMailboxError):  # missing store = nothing copied yet
        return False


def _check(src, dst, report):
    left = manifest(src)
    res = compare(left, manifest(dst))
    print(summary(res))
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
    for r in left:
        for w in r["warnings"]:
            print(f"  warning: {r['message_id']}: {w}", file=sys.stderr)
    return 0 if lossless(res) else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog="mailproof", description="Move mail between stores and prove nothing was lost.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", help="fingerprint every message in a store (JSON lines)")
    m.add_argument("store")
    for name, text in (("copy", "copy SRC to DST, then verify"), ("verify", "compare SRC and DST")):
        s = sub.add_parser(name, help=text)
        s.add_argument("src")
        s.add_argument("dst")
        s.add_argument("--report", help="write the full comparison as JSON")
    a = p.parse_args(argv)
    if a.cmd == "manifest":
        for r in manifest(a.store):
            print(json.dumps(r))
        return 0
    if a.cmd == "copy":
        print(f"copied {copy(a.src, a.dst)}")
    return _check(a.src, a.dst, a.report)


if __name__ == "__main__":
    sys.exit(main())
