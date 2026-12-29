"""Shared Cloudflare Workers AI calls for the linking probe. Reads credentials from the environment only."""
import json
import os
import time
import urllib.error
import urllib.request

BASE = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/ai"
HEAD = {"Authorization": f"Bearer {os.environ['CLOUDFLARE_AI_API_TOKEN']}", "Content-Type": "application/json"}


class Quota(Exception):
    """The provider refused for quota or billing reasons; stop the whole run."""


def post(path, body, tries=3):
    for attempt in range(tries):
        req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=HEAD)
        try:
            with urllib.request.urlopen(req, timeout=240) as res:
                return json.load(res)
        except urllib.error.HTTPError as err:
            text = err.read().decode(errors="replace")[:300]
            if "neuron" in text.lower() or "daily free allocation" in text.lower():
                raise Quota(text) from None
            if err.code not in (408, 429, 500, 502, 503, 504) or attempt == tries - 1:
                raise RuntimeError(f"HTTP {err.code} {text}") from None
        except OSError as err:
            if attempt == tries - 1:
                raise RuntimeError(type(err).__name__) from None
        time.sleep(3 * (attempt + 1))


def chat(model, system, user, max_tokens=4096):
    body = {"model": model, "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    res = post("/v1/chat/completions", body)
    return res["choices"][0]["message"].get("content") or "", res.get("usage") or {}


def embed(texts, model="@cf/baai/bge-m3"):
    out = []
    for i in range(0, len(texts), 50):
        out += post(f"/run/{model}", {"text": texts[i:i + 50]})["result"]["data"]
    return out
