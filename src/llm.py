"""Client for gpt-oss-120b over any OpenAI-compatible API, with a persistent cache."""
import json
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
from pathlib import Path
from urllib import request as http

from data import digest
from prompts import PROMPT_VERSION

# name: (key variable, base url, model id, USD per 1M input tokens, USD per 1M output tokens)
PROVIDERS = {
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b", 0.33, 0.71),
    "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "openai/gpt-oss-120b", 0.09, 0.36),
    "cerebras": ("CEREBRAS_API_KEY", "https://api.cerebras.ai/v1", "gpt-oss-120b", None, None),
    "together": ("TOGETHER_API_KEY", "https://api.together.xyz/v1", "openai/gpt-oss-120b", None, None),
    "fireworks": ("FIREWORKS_API_KEY", "https://api.fireworks.ai/inference/v1",
                  "accounts/fireworks/models/gpt-oss-120b", None, None),
    "huggingface": ("HF_TOKEN", "https://router.huggingface.co/v1", "openai/gpt-oss-120b", None, None),
}
PREFIXES = {"gsk_": "groq", "sk-or-": "openrouter", "csk-": "cerebras", "tgp_": "together",
            "fw_": "fireworks", "hf_": "huggingface"}


class LLMError(Exception):
    """The model could not be reached or configured. The run stops and can be resumed."""


class BadOutput(Exception):
    """The model answered, but not in the required shape."""


def load_env(path):
    env = {}
    path = Path(path)
    if path.is_file():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.removeprefix("export ").split("=", 1)
                env[k.strip()] = v.strip().strip("'\"")
    env.update({k: v for k, v in os.environ.items() if v})
    return {k: v for k, v in env.items() if v}


def config_from_env(env):
    key = env.get("LLM_API_KEY", "")
    name = env.get("LLM_PROVIDER", "").lower()
    if name and name not in PROVIDERS and name != "custom":
        raise LLMError(f"unknown LLM_PROVIDER {name!r}; use one of {', '.join(PROVIDERS)} or custom")
    if not name:
        if env.get("LLM_BASE_URL"):
            name = "custom"
        elif key:
            name = next((p for pre, p in PREFIXES.items() if key.startswith(pre)), "")
            if not name:
                raise LLMError("cannot tell the provider from LLM_API_KEY; set LLM_PROVIDER in .env")
        else:
            name = next((p for p, spec in PROVIDERS.items() if env.get(spec[0])), "")
    if not name:
        raise LLMError("no API key found. Put one in .env (LLM_API_KEY=...), or run with --no-llm")
    var, base, model, p_in, p_out = PROVIDERS.get(name, ("LLM_API_KEY", "", "openai/gpt-oss-120b", None, None))
    cfg = {"provider": name, "key": key or env.get(var, ""), "base_url": env.get("LLM_BASE_URL", base).rstrip("/"),
           "model": env.get("LLM_MODEL", model)}
    if cfg["base_url"] in ("https://api.groq.com", "https://api.groq.com/v1"):
        cfg["base_url"] = PROVIDERS["groq"][1]  # Groq serves its OpenAI-compatible API under /openai/v1
    if not cfg["base_url"]:
        raise LLMError("LLM_BASE_URL is required for a custom provider")
    if not cfg["key"] and name != "custom":
        raise LLMError(f"no API key for {name}; set LLM_API_KEY in .env")
    for field, default in (("PRICE_IN", p_in), ("PRICE_OUT", p_out)):
        raw = env.get(f"LLM_{field}_PER_M")
        cfg[field.lower()] = float(raw) if raw else default
    return cfg


def ssl_context():
    """Some macOS Python builds ship without CA certificates; fall back to the system bundle."""
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats()["x509_ca"] and Path("/etc/ssl/cert.pem").is_file():
        ctx.load_verify_locations("/etc/ssl/cert.pem")
    return ctx


def parse_json(text):
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise BadOutput("no JSON object in response")
    try:
        return json.loads(text[start:end + 1])
    except ValueError as e:
        raise BadOutput(f"invalid JSON: {e}") from e


class LLM:
    def __init__(self, cfg, store, namespace="main", temperature=0.6, transport=None):
        self.cfg, self.store, self.namespace, self.temperature = cfg, store, namespace, temperature
        self.transport = transport or self._post
        self.extras = True
        self.ssl = ssl_context()
        self.interval = self.next_slot = 0.0
        self.lock = threading.Lock()
        self.usage = {"calls": 0, "cached_calls": 0, "input_tokens": 0, "output_tokens": 0,
                      "cost_usd": 0.0, "model_seconds": 0.0}

    def _post(self, body):
        headers = {"Content-Type": "application/json", "User-Agent": "brookmere-review-migration/1.0"}
        if self.cfg["key"]:
            headers["Authorization"] = f"Bearer {self.cfg['key']}"
        url = self.cfg["base_url"] + "/chat/completions"
        delay, last, failures, throttled = 2.0, "", 0, 0
        while failures < 6 and throttled < 400:
            with self.lock:  # once throttled, all workers share one paced queue
                now = time.monotonic()
                slot = max(now, self.next_slot)
                if self.interval:
                    self.next_slot = slot + self.interval
            time.sleep(slot - now)
            req = http.Request(url, json.dumps(body).encode(), headers)
            try:
                with http.urlopen(req, timeout=120, context=self.ssl) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:300]
                if e.code == 400 and "json_validate_failed" in detail:
                    raise BadOutput("provider rejected generated JSON") from e
                if e.code in (400, 422) and "response_format" in body:
                    self.extras = False  # provider dislikes an optional parameter
                    body = {k: v for k, v in body.items() if k not in ("response_format", "reasoning_effort")}
                    continue
                if e.code not in (408, 409, 429) and e.code < 500:
                    raise LLMError(f"{self.cfg['provider']} returned HTTP {e.code}: {detail}") from e
                last = f"HTTP {e.code}: {detail}"
                wait = e.headers.get("retry-after", "")
                pause = float(wait) if re.fullmatch(r"\d+(\.\d+)?", wait) else delay
                if e.code == 429:
                    pause = min(max(pause, 1.0), 900.0)
                    throttled += 1
                    with self.lock:
                        if pause > 60 or not self.interval:
                            print(f"rate limited by {self.cfg['provider']}; waiting {pause:.0f}s", file=sys.stderr)
                        if pause <= 60:
                            self.interval = max(self.interval, min(pause, 10.0), 1.0)
                        self.next_slot = max(self.next_slot, time.monotonic() + pause)
                    continue
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
                if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
                    raise LLMError(f"TLS certificate check failed: {e.reason}") from e
                last, pause = str(e), delay
            failures += 1
            print(f"model request failed ({last[:120]}); retrying in {min(pause, 60):.0f}s", file=sys.stderr)
            time.sleep(min(pause, 60))
            delay = min(delay * 2, 60)
        raise LLMError(f"model unavailable after retries ({last}). Finished calls are cached; rerun to resume.")

    def _record(self, entry, cached):
        with self.lock:
            self.usage["calls"] += 1
            self.usage["cached_calls"] += cached
            for k in ("input_tokens", "output_tokens", "model_seconds"):
                self.usage[k] += entry[k]
            if entry["cost_usd"] is None or self.usage["cost_usd"] is None:
                self.usage["cost_usd"] = None
            else:
                self.usage["cost_usd"] += entry["cost_usd"]

    def _cost(self, usage, tin, tout):
        if isinstance(usage.get("cost"), (int, float)):
            return float(usage["cost"])
        if self.cfg["price_in"] is None or self.cfg["price_out"] is None:
            return None
        return (tin * self.cfg["price_in"] + tout * self.cfg["price_out"]) / 1e6

    def ask(self, system, payload, validate, sample=0):
        """Return validated JSON, or None if the model kept answering badly.

        Every answer is cached, so reruns and restarts reuse it.
        """
        user = json.dumps(payload, ensure_ascii=False)
        key = digest([self.namespace, self.cfg["model"], PROMPT_VERSION, self.temperature, system, user, sample])
        hit = self.store.cache_get(key)
        if hit:
            self._record(hit, True)
            return hit["answer"]
        entry = {"answer": None, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "model_seconds": 0.0}
        for attempt in range(3):
            body = {"model": self.cfg["model"], "temperature": self.temperature, "seed": sample * 10 + attempt,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if self.extras:
                body.update(response_format={"type": "json_object"}, reasoning_effort="low")
            t0 = time.monotonic()
            try:
                resp = self.transport(body)
            except BadOutput:
                continue
            entry["model_seconds"] += time.monotonic() - t0
            usage = resp.get("usage") or {}
            tin, tout = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
            entry["input_tokens"] += tin
            entry["output_tokens"] += tout
            cost = self._cost(usage, tin, tout)
            entry["cost_usd"] = None if cost is None or entry["cost_usd"] is None else entry["cost_usd"] + cost
            try:
                entry["answer"] = validate(parse_json(resp["choices"][0]["message"].get("content")))
                break
            except (BadOutput, KeyError, IndexError, TypeError, AttributeError):
                continue
        entry = self.store.cache_put(key, entry)
        self._record(entry, False)
        return entry["answer"]
