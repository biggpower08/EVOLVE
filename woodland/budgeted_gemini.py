"""Explicitly authorized Gemini generation with a durable reservation ledger."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import isfinite
import json
from pathlib import Path
from queue import Empty, Queue
from threading import Lock, Thread
from urllib.request import Request, build_opener

from . import shared_decisions as shared
from .policy import Gemini, NoRedirect
from .runs import write_json

MODEL = "gemini-3.1-flash-lite"
ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
INPUT_LIMIT, MODEL_OUTPUT_LIMIT = 1_048_576, 65_536
INPUT_NANODOLLARS, OUTPUT_NANODOLLARS = 250, 1500
NANODOLLARS = 1_000_000_000
MAX_WIRE_BYTES = 128_000


def dollars(value):
    try:
        usd = Decimal(value)
        if not usd.is_finite() or not 0 < usd <= 100:
            raise ValueError
        amount = usd*NANODOLLARS
        if amount != amount.to_integral_value():
            raise ValueError
        return int(amount)
    except (InvalidOperation, ValueError):
        raise ValueError("Use a positive USD amount up to 100 with at most 9 decimal places.") from None


@dataclass(frozen=True)
class Limits:
    per_request: int
    per_study: int
    max_output_tokens: int = 1024
    timeout: float = 30.

    def __post_init__(self):
        if (any(type(value) is not int or value < 0 for value in (self.per_request, self.per_study)) or
                bool(self.per_request) != bool(self.per_study) or
                not 256 <= self.max_output_tokens <= 4096 or not isfinite(self.timeout) or not 0 < self.timeout <= 120):
            raise ValueError("Invalid ceilings, output token cap or timeout.")

    @property
    def reservation(self):
        # Reserve the model's full output window for possible reasoning as well as the
        # configured visible cap. No client-side guess about request framing is needed.
        return INPUT_LIMIT*INPUT_NANODOLLARS + (MODEL_OUTPUT_LIMIT+self.max_output_tokens)*OUTPUT_NANODOLLARS


def config(limits):
    return {
        "model": MODEL, "endpoint": ENDPOINT, "timeout_seconds": limits.timeout,
        "generation": {"temperature": 0, "candidateCount": 1, "maxOutputTokens": limits.max_output_tokens,
                       "responseMimeType": "application/json", "thinkingConfig": {"thinkingLevel": "MINIMAL"}},
        "rate_nanodollars_per_input_token": INPUT_NANODOLLARS,
        "rate_nanodollars_per_output_token": OUTPUT_NANODOLLARS,
        "per_request_nanodollars": limits.per_request, "per_study_nanodollars": limits.per_study,
        "reservation_nanodollars": limits.reservation,
    }


def _provider_schema(schema):
    if "const" in schema:
        return {"type": "string", "enum": [schema["const"]]}
    out = {key: schema[key] for key in ("type", "enum", "required", "additionalProperties", "minItems", "maxItems")
           if key in schema}
    if "enum" in out and "type" not in out:
        out["type"] = "string"
    if "properties" in schema:
        out["properties"] = {key: _provider_schema(value) for key, value in schema["properties"].items()}
    if "items" in schema:
        out["items"] = _provider_schema(schema["items"])
    return out


def authorized_key():
    # Reuse the existing credential reader. Do not use the legacy generation path.
    configured = Gemini.local()
    if configured.model != MODEL:
        raise ValueError(f"Set GEMINI_MODEL to {MODEL} for this protocol.")
    return configured._key


def https_transport(key, payload, timeout):
    request = Request(ENDPOINT, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    with build_opener(NoRedirect).open(request, timeout=timeout) as response:
        raw = response.read(MAX_WIRE_BYTES+1)
    if len(raw) > MAX_WIRE_BYTES:
        raise ValueError("Oversized provider response.")
    return json.loads(raw)


def _account(response, limits):
    usage = response["usageMetadata"]
    prompt, total = (usage[key] for key in ("promptTokenCount", "totalTokenCount"))
    output, thoughts, tool = (usage.get(key, 0) for key in
                              ("candidatesTokenCount", "thoughtsTokenCount", "toolUsePromptTokenCount"))
    if (any(type(n) is not int or n < 0 for n in (prompt, total, output, thoughts, tool)) or
            tool or prompt > INPUT_LIMIT or output > limits.max_output_tokens or
            total < prompt+output+thoughts or total-prompt > MODEL_OUTPUT_LIMIT+limits.max_output_tokens):
        raise ValueError("Unexpected billed token counts.")
    # Account for any billed residual rather than assuming only visible text was billed.
    charge = prompt*INPUT_NANODOLLARS + (total-prompt)*OUTPUT_NANODOLLARS
    counts = {"prompt": prompt, "visible_output": output, "thoughts": thoughts, "total": total}
    return counts, charge


def _text(response):
    try:
        [candidate] = response["candidates"]
        if candidate["finishReason"] == "STOP":
            return "".join(part["text"] for part in candidate["content"]["parts"] if not part.get("thought"))
    except (KeyError, TypeError, ValueError):
        pass
    # Let the common validator record a bounded retry for a settled, unusable result.
    return ""


class BudgetedGemini:
    model_id = MODEL

    def __init__(self, path, key, limits, *, authorized=False, unbilled_project=False, transport=https_transport):
        if not authorized or not key:
            raise ValueError("Live generation requires explicit authorization and a local credential.")
        if unbilled_project != (limits.per_request == 0):
            raise ValueError("Free authorization requires zero USD ceilings and an unbilled project.")
        self.path, self.limits, self._key, self.transport = Path(path), limits, key, transport
        self.unbilled_project = unbilled_project
        self.settings = {**config(limits), "billing_mode": "operator_attested_unbilled" if unbilled_project else "paid"}
        if unbilled_project:
            self.settings["reservation_nanodollars"] = 0
        self.lock = Lock()
        self.state = {"provider": "gemini", "configuration": self.settings, "requests": [],
                      "estimated_nanodollars": 0, "unsettled_nanodollars": 0, "halt_reason": None}
        # An existing journal is never reused after crashes, timeouts or completion.
        with self.path.open("x", encoding="utf-8") as stream:
            json.dump(self.state, stream)

    def _save(self):
        write_json(self.path, self.state)

    def evidence(self, tick):
        return {"provider": "gemini", "provider_requests": sum(r["tick"] == tick for r in self.state["requests"]),
                "billing_ledger": self.path.name}

    def propose(self, observation):
        if not self.lock.acquire(blocking=False):
            raise shared.StopRequests("A provider request is already in progress.")
        try:
            return self._propose(observation)
        finally:
            self.lock.release()

    def _propose(self, observation):
        if self.state["halt_reason"]:
            raise shared.StopRequests("Provider calls are disabled for the rest of this study.")
        reserve = self.settings["reservation_nanodollars"]
        spent = self.state["estimated_nanodollars"] + self.state["unsettled_nanodollars"]
        if reserve > self.limits.per_request or spent+reserve > self.limits.per_study:
            raise shared.StopRequests("Configured spending ceiling cannot cover the request reservation.")
        prompt = shared.model_prompt(observation)
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {**self.settings["generation"], "responseJsonSchema": _provider_schema(shared.SCHEMA)},
        }
        request = {"id": len(self.state["requests"])+1, "tick": observation["tick"], "prompt": prompt,
                   "prompt_version": shared.PROMPT, "status": "reserved", "reserved_nanodollars": reserve}
        self.state["requests"].append(request)
        self.state["unsettled_nanodollars"] += reserve
        self._save()
        returned = Queue(maxsize=1)

        def invoke():
            try:
                returned.put((True, self.transport(self._key, payload, self.limits.timeout)))
            except Exception:
                returned.put((False, None))

        Thread(target=invoke, daemon=True).start()
        try:
            success, response = returned.get(timeout=self.limits.timeout)
        except Empty:
            self._halt(request, "timeout")
            raise TimeoutError("Provider timed out. No further requests will be sent.") from None
        except KeyboardInterrupt:
            self._halt(request, "interrupted")
            raise
        if not success:
            self._halt(request, "transport_error")
            raise shared.StopRequests("Transport failed with unknown billing. Provider requests stopped.")
        try:
            usage, paid_rate_value = _account(response, self.limits)
        except (KeyError, TypeError, ValueError):
            self._halt(request, "unverified_usage")
            raise shared.StopRequests("Provider usage could not be reconciled. Provider requests stopped.") from None
        charge = 0 if self.unbilled_project else paid_rate_value
        request.update(status="settled", tokens=usage, estimated_nanodollars=charge,
                       paid_rate_equivalent_nanodollars=paid_rate_value)
        model_version = response.get("modelVersion")
        if isinstance(model_version, str) and model_version.startswith("gemini-"):
            request["reported_model_version"] = model_version[:100]
        self.state["estimated_nanodollars"] += charge
        self.state["unsettled_nanodollars"] -= reserve
        self._save()
        return _text(response), {"request_id": request["id"], "tokens": usage, "estimated_nanodollars": charge}

    def _halt(self, request, reason):
        request["status"] = reason
        self.state["halt_reason"] = reason
        self._save()
