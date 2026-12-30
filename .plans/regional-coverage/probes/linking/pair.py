"""Pair the finder and the confirmer of the probe: a link is kept when both name it, and score the pair against gold.json."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
FINDER = "res-deepseek-v4.1-flash-1214.json"
CONFIRMER = "res-glm-5.3.json"


def load(name):
    """Return the ids of each row of one result file, by row number; a missing file stops the run."""
    path = HERE / "results" / name
    if not path.exists():
        sys.exit(f"missing result file: {path}")
    return {row["n"]: row["ids"] for row in json.loads(path.read_text(encoding="utf-8"))["rows"]}


def linked(finder, confirmer):
    """Return the numbers both models name; an invalid reply from either one links nothing."""
    if finder is None or confirmer is None:
        return set()
    return set(finder) & set(confirmer)


gold = {g["n"]: g for g in json.loads((HERE / "gold.json").read_text(encoding="utf-8"))}
finder, confirmer = load(FINDER), load(CONFIRMER)
wrong = found = required = invalid = 0
for n in sorted(gold):
    req = set(gold[n]["required"])
    ok = req | set(gold[n]["acceptable"])
    picked = linked(finder.get(n), confirmer.get(n))
    invalid += finder.get(n) is None or confirmer.get(n) is None
    wrong += len(picked - ok)
    found += len(picked & req)
    required += len(req)
print(f"entries: {len(gold)}")
print(f"wrong links: {wrong}")
print(f"found links: {found} of {required}")
print(f"invalid rows: {invalid}")
