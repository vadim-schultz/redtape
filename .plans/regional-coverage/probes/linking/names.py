"""Derive the issued document's name from each issuance service title (stands in for the FIM standard name)."""
import concurrent.futures as cf_
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cf

SYSTEM = (
    "You get German titles of public-administration services. Each service issues a document or permit, or not. "
    "For each, give the short official German name of the paper the applicant receives (for example "
    "'Personalausweis', 'Baugenehmigung', 'Gaststättenerlaubnis'). No verbs such as beantragen. "
    "Use null when the service gives no document. Answer with JSON only: {\"<number>\": \"<name or null>\", ...}"
)


def batch(chunk):
    user = "\n".join(f"{i}. {title}" for i, (_, title) in enumerate(chunk, 1))
    for _ in range(2):
        text, usage = cf.chat("@cf/openai/gpt-oss-120b", SYSTEM, user, 8000)
        found = re.search(r"\{.*\}", text, re.S)
        try:
            data = json.loads(found[0])
            return {chunk[int(k) - 1][0]: v for k, v in data.items()}, usage
        except (TypeError, ValueError, IndexError):
            continue
    return {}, {}


items = list(json.loads((HERE / "issued_raw.json").read_text()).items())
chunks = [items[i:i + 40] for i in range(0, len(items), 40)]
names, failed = {}, 0
with cf_.ThreadPoolExecutor(4) as pool:
    for got, _ in pool.map(batch, chunks):
        failed += not got
        names.update({k: v for k, v in got.items() if v and str(v).lower() != "null"})
docs = {}
for key, name in names.items():
    norm = re.sub(r"[^a-zäöüß0-9]+", " ", name.lower()).strip()
    docs.setdefault(norm, {"name": name, "keys": []})["keys"].append(key)
(HERE / "docs.json").write_text(json.dumps(list(docs.values()), ensure_ascii=False, indent=1))
print(f"keys={len(items)} named={len(names)} distinct_documents={len(docs)} failed_batches={failed}")
