"""Ask each model which offered documents an entry asks for, and score it against gold.json."""
import concurrent.futures as cf_
import json
import pathlib
import re
import statistics
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cf

SYSTEM = (
    "You get one entry from the list of required documents of a German public service, and a numbered list of "
    "documents that public authorities issue. Choose the listed documents that the entry asks the applicant to "
    "provide. Choose a document only when the entry names it or a synonym of it. An application form, a general "
    "word, a related topic or a document of the same family is not a match. Most entries match nothing. "
    "Answer with JSON only: {\"ids\": [numbers]} and use {\"ids\": []} when nothing matches."
)
MODELS = [
    "@cf/zai-org/glm-5.3", "@cf/deepseek-ai/deepseek-v4.1-flash-1214", "@cf/qwen/qwen3.8-27b",
    "@cf/openai/gpt-oss-120b", "@cf/openai/gpt-oss-20b", "@cf/google/gemma-4-26b-a4b-it",
    "@cf/zai-org/glm-4.7-flash", "@cf/thinkingmachines/inkling-2-small",
    "@cf/mistralai/mistral-small-3.1-24b-instruct", "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
]
ITEMS = json.loads((HERE / "items.json").read_text())


def ask(model, item):
    listing = "\n".join(f"{i}. {name}" for i, name in enumerate(item["offered"], 1))
    start = time.monotonic()
    try:
        text, usage = cf.chat(model, SYSTEM, f"Entry: {item['entry']}\n\nDocuments:\n{listing}")
    except cf.Quota:
        raise
    except Exception as err:
        return {"n": item["n"], "ids": None, "error": str(err)[:200], "seconds": time.monotonic() - start}
    found = re.findall(r"\{[^{}]*\"ids\"[^{}]*\}", text)
    try:
        ids = [int(i) for i in json.loads(found[-1])["ids"]]
    except (IndexError, ValueError, TypeError, KeyError):
        ids = None
    return {"n": item["n"], "ids": ids, "raw": None if ids is not None else text[:300], "usage": usage,
            "seconds": time.monotonic() - start}


def main():
    for model in sys.argv[1:] or MODELS:
        out = HERE / f"res-{model.split('/')[-1]}.json"
        if out.exists():
            continue
        probe = ask(model, ITEMS[0])
        if probe["ids"] is None and probe.get("error"):
            print(model, "SKIPPED", probe["error"], flush=True)
            continue
        with cf_.ThreadPoolExecutor(8) as pool:
            rows = [probe] + list(pool.map(lambda it: ask(model, it), ITEMS[1:]))
        out.write_text(json.dumps({"model": model, "rows": rows}, ensure_ascii=False))
        bad = sum(r["ids"] is None for r in rows)
        print(f"{model} done invalid={bad} median_s={statistics.median(r['seconds'] for r in rows):.1f}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except cf.Quota as err:
        print("STOPPED on quota:", err)
        sys.exit(3)
