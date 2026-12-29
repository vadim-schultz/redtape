import json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cf, run
original = cf.chat
cf.chat = lambda model, system, user, max_tokens=4096: original(model, system, user, 16000)
for name in ("glm-5.3", "qwen3.8-27b"):
    path = HERE / f"res-{name}.json"
    data = json.loads(path.read_text())
    (HERE / f"first-{name}.json").write_text(path.read_text())
    bad = [r["n"] for r in data["rows"] if r["ids"] is None]
    for n in bad:
        data["rows"][n] = run.ask(data["model"], run.ITEMS[n])
    path.write_text(json.dumps(data, ensure_ascii=False))
    print(name, "retried", len(bad), "still invalid", sum(r["ids"] is None for r in data["rows"]))
