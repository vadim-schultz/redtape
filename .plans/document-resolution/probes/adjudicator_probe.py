"""Live adjudicator probe for document resolution (chapter D7).

Reads ``gold_offered_v1.json`` (the candidate, its five offered documents and
the true answer) and asks each candidate model once per item, through the same
request builder, client and reply parser that the resolve worker uses. It
writes one JSON file with the per-call rows and the per-model summary. It
prints no credential, and it prints only the summary lines.
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import pathlib
import statistics
import sys
from typing import Any
from uuid import UUID

import httpx

from discovery_ingest.extract.llm.endpoints import endpoint_url
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.resolution.adapter import _body
from discovery_ingest.resolution.models import ClaimedPacket, PacketDocument
from discovery_ingest.resolution.prompt import build_request
from discovery_ingest.resolution.reply import parse_reply
from discovery_ingest.resolution.verdict import NONE_REPLY

HERE = pathlib.Path(__file__).resolve().parent
RUN_DATE = dt.datetime.now(dt.UTC).date().isoformat()
OUT = HERE / "out" / f"adjudicator-{RUN_DATE}.json"
MODELS = (
    "@cf/google/gemma-4-26b-a4b-it",
    "@cf/openai/gpt-oss-20b",
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
)
"""The three candidates named in O-7 and the repo's Llama, one process each."""
VALID_RATE_GATE = 0.95
AGREEMENT_GATE = 0.90


def _packet(item: dict[str, Any]) -> ClaimedPacket:
    """Return the claimed packet the worker would see for one gold item."""
    docs = [
        PacketDocument(
            document_id=UUID(doc["candidate_id"]),
            title_i18n={"de": doc["title"]},
            raw_score=0.0,
            confidence=0.0,
        )
        for doc in item["offered"]
    ]
    return ClaimedPacket(
        task_id=UUID(int=0),
        candidate_id=UUID(item["candidate_id"]),
        title=item["title"],
        lease_expires_at=dt.datetime.now(dt.UTC),
        documents=docs,
    )


OUTPUT_LIMIT = 2048
"""Reasoning models spend output tokens before the answer, so the probe allows more than the worker's 64."""


def _call(model: str, settings: LlmSettings, item: dict[str, Any], offered: set[str]) -> dict[str, Any]:
    """Ask the model once through the worker's request and return the row for this item."""
    request = build_request(_packet(item))
    body = {**_body(request), "max_tokens": OUTPUT_LIMIT}
    row: dict[str, Any] = {"candidate_id": item["candidate_id"], "truth": item["truth"]}
    try:
        content, usage = _post(model, settings, body)
    except Exception as err:  # the probe records each failure and continues
        row.update(valid=False, agree=False, reply=None, tokens=None, error=type(err).__name__)
        return row
    reply = parse_reply(content) if content else None
    valid = reply is not None and (reply.document_id == NONE_REPLY or reply.document_id in offered)
    answer = reply.document_id if valid and reply is not None else None
    row.update(valid=valid, agree=valid and answer == item["truth"], reply=answer, tokens=usage, error=None)
    return row


def _post(model: str, settings: LlmSettings, body: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """Return the answer text and the token usage of one chat call, or raise on a transport or HTTP error."""
    account, token = settings.ai_credentials()
    response = httpx.post(endpoint_url(account, "run", model), json=body,
                          headers={"Authorization": f"Bearer {token}"}, timeout=180)
    if response.status_code >= 400:
        raise RuntimeError(f"HTTP {response.status_code}")
    result = response.json()["result"]
    message = result["choices"][0]["message"]
    usage = result.get("usage", {}) or {}
    return message.get("content"), {"prompt": usage.get("prompt_tokens"), "completion": usage.get("completion_tokens")}


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the gate numbers for one model's rows."""
    n = len(rows)
    partner = [r for r in rows if r["truth"] != NONE_REPLY]
    none_truth = [r for r in rows if r["truth"] == NONE_REPLY]
    neurons: list[float] = []
    errors = collections.Counter(r["error"] for r in rows if r["error"])
    valid_rate = sum(r["valid"] for r in rows) / n
    agreement = sum(r["agree"] for r in rows) / n
    return {
        "items": n,
        "valid_json_rate": round(valid_rate, 4),
        "agreement": round(agreement, 4),
        "agreement_when_partner_exists": round(sum(r["agree"] for r in partner) / len(partner), 4) if partner else None,
        "agreement_when_none": round(sum(r["agree"] for r in none_truth) / len(none_truth), 4) if none_truth else None,
        "completion_tokens_median": statistics.median([r["tokens"]["completion"] for r in rows if r.get("tokens") and r["tokens"].get("completion") is not None] or [0]),
        "errors": dict(errors),
        "passes_gate": valid_rate >= VALID_RATE_GATE and agreement >= AGREEMENT_GATE,
    }


def main() -> int:
    """Run one model (named on the command line) over the gold items and write its JSON result."""
    model = sys.argv[1]
    items = json.loads((HERE / "gold_offered_v1.json").read_text(encoding="utf-8"))
    settings = LlmSettings()
    rows: list[dict[str, Any]] = []
    slug = model.split("/")[-1]
    out = HERE / "out" / f"adjudicator-{slug}-{RUN_DATE}.json"
    out.parent.mkdir(exist_ok=True)
    checkpoint = HERE / "out" / f"adjudicator-{slug}-{RUN_DATE}.checkpoint.json"
    for index, item in enumerate(items, 1):
        offered = {doc["candidate_id"] for doc in item["offered"]}
        rows.append(_call(model, settings, item, offered))
        if index % 10 == 0:
            checkpoint.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    summary = _summary(rows)
    report = {"model": model, "run_date": RUN_DATE, "items": len(items), "output_limit": OUTPUT_LIMIT,
              "gates": {"valid_json_rate_at_least": VALID_RATE_GATE, "agreement_at_least": AGREEMENT_GATE},
              "spend_cap": "none (user decision 2026-12-08: paid account; cap ignored)", "summary": summary, "rows": rows}
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{model}: valid={summary['valid_json_rate']} agree={summary['agreement']} "
          f"errors={summary['errors']} gate={summary['passes_gate']}")
    print(f"wrote {out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
