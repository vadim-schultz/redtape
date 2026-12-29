"""Draw a mention-weighted sample of required entries and attach the 10 nearest documents."""
import json
import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cf

entries = json.loads((HERE / "entries.json").read_text())
docs = json.loads((HERE / "docs.json").read_text())
rng = random.Random(7)
texts, weights = list(entries), list(entries.values())
sample = []
while len(sample) < 120:
    pick = rng.choices(texts, weights)[0]
    if pick not in sample:
        sample.append(pick)


def unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


doc_vecs = [unit(v) for v in cf.embed([d["name"] for d in docs])]
items = []
for i, (text, vec) in enumerate(zip(sample, map(unit, cf.embed([t[:2000] for t in sample])))):
    scored = sorted(((sum(a * b for a, b in zip(vec, d)), j) for j, d in enumerate(doc_vecs)), reverse=True)[:10]
    items.append({"n": i, "entry": text, "offered": [docs[j]["name"] for _, j in scored]})
(HERE / "items.json").write_text(json.dumps(items, ensure_ascii=False, indent=1))
for it in items:
    print(f"#{it['n']} {it['entry'][:170]}")
    print("   " + " | ".join(f"{k}:{name}" for k, name in enumerate(it["offered"], 1)))
