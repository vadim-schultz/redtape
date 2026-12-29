import collections, json, pathlib, statistics
HERE = pathlib.Path(__file__).resolve().parent
gold = {g["n"]: g for g in json.loads((HERE / "gold.json").read_text())}
price = {}
for m in json.loads((HERE / "models.json").read_text())["result"]:
    p = {x["property_id"]: x["value"] for x in m.get("properties", [])}.get("price")
    if isinstance(p, list):
        price[m["name"]] = {x["unit"]: x["price"] for x in p}
rows_out = []
votes = collections.defaultdict(dict)
for f in sorted((HERE / "results").glob("res-*.json")):
    d = json.loads(f.read_text())
    exact = tp = fp = need = got = false_on_none = none_items = invalid = 0
    pin = pout = 0
    for r in d["rows"]:
        g = gold[r["n"]]
        req, ok = set(g["required"]), set(g["required"]) | set(g["acceptable"])
        u = r.get("usage") or {}
        pin += u.get("prompt_tokens") or 0
        pout += u.get("completion_tokens") or 0
        if r["ids"] is None:
            invalid += 1
            need += len(req)
            continue
        ids = set(r["ids"])
        votes[r["n"]][d["model"]] = ids
        exact += req <= ids <= ok
        tp += len(ids & ok); fp += len(ids - ok)
        need += len(req); got += len(ids & req)
        if not req:
            none_items += 1
            false_on_none += bool(ids - ok)
    pr = price.get(d["model"], {})
    pin_p = next((v for k, v in pr.items() if "input" in k and "cached" not in k), None)
    pout_p = next((v for k, v in pr.items() if "output" in k), None)
    cost = (pin * pin_p + pout * pout_p) / 1e6 / len(d["rows"]) * 10000 if pin_p is not None and pout_p is not None else None
    rows_out.append((exact / len(d["rows"]), d["model"].split("/")[-1], tp / (tp + fp) if tp + fp else 0, got / need,
                     false_on_none, none_items, invalid, statistics.median(r["seconds"] for r in d["rows"]), cost, fp))
print(f"{'model':34}{'exact':>7}{'link-prec':>10}{'link-rec':>9}{'wrong links':>12}{'invalid':>8}{'med s':>7}{'$/10k':>8}")
for e, m, p, rc, fn, ni, inv, s, c, fp in sorted(rows_out, reverse=True):
    print(f"{m:34}{e:7.2f}{p:10.2f}{rc:9.2f}{fp:12}{inv:8}{s:7.1f}{c if c is None else round(c,2)!s:>8}")
# disagreement with the key that most models share
print("\nitems where 6+ models agree with each other and not with the key:")
items = json.loads((HERE / "items.json").read_text())
for n, v in sorted(votes.items()):
    common, count = collections.Counter(frozenset(x) for x in v.values()).most_common(1)[0]
    g = gold[n]
    if count >= 6 and not (set(g["required"]) <= common <= set(g["required"]) | set(g["acceptable"])):
        names = [items[n]["offered"][i - 1] for i in common if 0 < i <= len(items[n]["offered"])]
        keyn = [items[n]["offered"][i - 1] for i in g["required"]]
        print(f"#{n} ({count}/{len(v)}) {items[n]['entry'][:110]!r}\n     models={names} key={keyn}")
