# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 NOVA TECHT MUHENDISLIK VE TICARET LIMITED SIRKETI
"""Compare two manifests and say exactly what was kept, changed or lost."""
from collections import defaultdict

# Matched in this order; each step only sees what earlier steps left over.
STEPS = (
    ("identical", lambda r: (r["folder"], r["raw"])),        # same bytes, same folder
    ("equivalent", lambda r: (r["folder"], r["content"])),   # bytes differ, headers+parts identical
    ("moved", lambda r: r["raw"]),                           # same bytes, other folder
    ("changed", lambda r: r["message_id"] or None),          # same Message-ID, different content: damage
)
LOSS = ("changed", "missing", "flags_lost")


def compare(src: list, dst: list) -> dict:
    res = {}
    for name, key in STEPS:
        pool = defaultdict(list)
        for r in dst:
            pool[key(r)].append(r)
        res[name], left = [], []
        for r in src:
            k = key(r)
            if k is not None and pool[k]:
                res[name].append((r, pool[k].pop()))
            else:
                left.append(r)
        src, dst = left, [r for v in pool.values() for r in v]
    res["missing"], res["extra"] = src, dst
    res["flags_lost"] = [(s, d) for n in ("identical", "equivalent", "moved") for s, d in res[n]
                         if s["flags"] is not None and d["flags"] is not None and s["flags"] != d["flags"]]
    return res


def lossless(res: dict) -> bool:
    return not any(res[k] for k in LOSS)


def summary(res: dict) -> str:
    lines = [f"{k:11} {len(v)}" for k, v in res.items()]
    for k in LOSS + ("extra",):
        for item in res[k][:10]:
            r = item[0] if isinstance(item, tuple) else item
            lines.append(f"  {k}: [{r['folder'] or '/'}] {r['message_id'] or '(no id)'} "
                         f"{r['headers'].get('subject', '')[:60]}")
    lines.append("RESULT: LOSSLESS" if lossless(res) else "RESULT: LOSS DETECTED")
    return "\n".join(lines)
