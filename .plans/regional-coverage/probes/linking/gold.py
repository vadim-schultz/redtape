"""Hand labels for the 120 sampled entries: written by Claude before any model run; unverified by a person."""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
# item -> (documents that must be chosen, documents that may also be chosen)
LINKS = {10: ([3], []), 16: ([3], [1]), 30: ([3], [9]), 33: ([1], [8]), 42: ([2, 3], []), 47: ([1, 9], [2, 4]),
         55: ([1], []), 61: ([1], [5]), 62: ([2], [3]), 65: ([1], []), 68: ([1], []), 74: ([1, 2], []),
         80: ([1], []), 81: ([], [8]), 86: ([4], [6, 1]), 89: ([3], [1, 2, 4]), 90: ([1], []), 96: ([1], [4]),
         100: ([], [3, 2, 5]), 102: ([], [2]), 109: ([1], []), 110: ([3], []), 115: ([1], [2, 4]),
         117: ([8, 3], [2, 4, 1])}
APPLICATION = {21, 27, 29, 38, 41, 43, 46, 85, 88}
NOT_A_DOCUMENT = {1, 2, 3, 5, 6, 12, 13, 15, 18, 25, 31, 35, 48, 63, 64, 76, 82, 95, 99, 100, 105, 114, 116, 119}
items = json.loads((HERE / "items.json").read_text())
gold = []
for it in items:
    n = it["n"]
    req, acc = LINKS.get(n, ([], []))
    kind = ("issued" if req else "application" if n in APPLICATION else "fragment" if n in NOT_A_DOCUMENT else "other")
    gold.append({"n": n, "required": req, "acceptable": acc, "kind": kind})
(HERE / "gold.json").write_text(json.dumps(gold))
import collections
print(dict(collections.Counter(g["kind"] for g in gold)))
