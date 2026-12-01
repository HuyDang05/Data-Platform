"""Frugal, fail-safe use of a (free-tier) model for document reading in M06.

The model is a scarce resource: every call costs quota on a free tier with a
small requests-per-minute and requests-per-day allowance.  This module makes
sure it is used only where it is irreplaceable and never becomes a single
point of failure:

* gating     - the rule engine asks only for documents that need reading;
* caching    - an answer is stored by (profile, prompt, document content,
               catalog) and reused by every later run, so a re-run costs 0 calls;
* budgets    - per-step and per-day ceilings (the day follows the provider's
               Pacific-time reset) plus a minimum interval between calls;
* resilience - 429 waits for the advised delay (bounded) and retries; 503/timeouts
               back off (10s/30s/60s) and retry up to 3 times; a daily
               quota or an unavailable provider opens a circuit, after which
               the step continues with rules only;
* evidence   - every topic / claim / type the model returns must quote text
               that really is on the cited line; anything else is discarded.
"""

from __future__ import annotations

import re
import time
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from data_platform.layer2_processing.m06_semantic_enrichment.domain.canonicalization import digest
from data_platform.layer2_processing.m06_semantic_enrichment.ports.model import (
    DocumentReaderModelPort,
    DocumentReadingRequest,
    DocumentReadingResult,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    UnitOfWorkFactory,
)

from .rule_engine import DocumentQuestion

#: Free-tier daily quotas reset at midnight Pacific time (standard offset).
_QUOTA_DAY = timezone(timedelta(hours=-8))
#: Configuration failures that will not heal within a step (wrong key/model name).
_PERMANENT_FAILURES = frozenset({"MODEL_AUTH_REJECTED", "MODEL_NOT_FOUND", "MODEL_KEY_MALFORMED"})
#: Provider-side hiccups worth a bounded retry before giving the document to the rules.
_TRANSIENT_FAILURES = frozenset({"MODEL_SERVER_ERROR", "MODEL_TIMEOUT", "MODEL_CONNECT_ERROR"})
_POLARITIES = frozenset({"POSITIVE", "NEGATIVE"})
_MODALITIES = frozenset({"FACT", "ALLEGATION", "REQUIREMENT", "INFERENCE", "PERMISSION"})


@dataclass(frozen=True, slots=True)
class AssistLimits:
    requests_per_minute: int = 5
    daily_request_limit: int = 200
    max_calls_per_step: int = 20
    max_rate_limit_retries: int = 2
    #: Retries for transient server overload (HTTP 503 "high demand") and timeouts.
    max_unavailable_retries: int = 3
    unavailable_backoff_seconds: tuple[float, ...] = (10.0, 30.0, 60.0)
    max_wait_seconds: float = 65.0
    max_lines: int = 220
    max_line_chars: int = 400


@dataclass(slots=True)
class AssistStats:
    asked: int = 0
    calls: int = 0
    cache_hits: int = 0
    skipped_budget: int = 0
    skipped_circuit: int = 0
    failures: int = 0
    retries: int = 0
    rejected_items: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    states: Counter[str] = field(default_factory=Counter)

    def as_dict(self) -> dict[str, Any]:
        return {
            "asked": self.asked,
            "calls": self.calls,
            "cache_hits": self.cache_hits,
            "skipped_budget": self.skipped_budget,
            "skipped_circuit": self.skipped_circuit,
            "failures": self.failures,
            "retries": self.retries,
            "rejected_items": self.rejected_items,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "states": dict(self.states),
        }


def _normalize(text: str) -> str:
    folded = unicodedata.normalize("NFC", text).casefold()
    return re.sub(r"\s+", " ", folded).strip()


def verify_quote(lines: tuple[str, ...], line: int, quote: str) -> bool:
    """The quote must overlap the cited line (it may straddle into a neighbour)."""
    needle = _normalize(quote)
    if len(needle) < 4 or not 1 <= line <= len(lines):
        return False
    index = line - 1
    cited = _normalize(lines[index])
    before = _normalize(lines[index - 1]) + " " if index > 0 else ""
    after = " " + _normalize(lines[index + 1]) if index + 1 < len(lines) else ""
    window = before + cited + after
    lo, hi = len(before), len(before) + len(cited)
    position = window.find(needle)
    while position != -1:
        if position < hi and position + len(needle) > lo:
            return True
        position = window.find(needle, position + 1)
    return False


class ModelAssist:
    def __init__(
        self,
        model: DocumentReaderModelPort,
        uow_factory: UnitOfWorkFactory,
        *,
        limits: AssistLimits | None = None,
        catalog: dict[str, Any] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._model = model
        self._uow_factory = uow_factory
        self._limits = limits or AssistLimits()
        self._catalog = catalog or {}
        self._monotonic = monotonic
        self._sleep = sleep
        self._now = now
        self._last_call: float | None = None
        self._circuit_until: datetime | None = None
        self._circuit_reason: str | None = None
        self.stats = AssistStats()
        self._step_calls = 0
        self._heartbeat: Callable[[], None] = lambda: None

    # -- identity -----------------------------------------------------------
    @property
    def profile_digest(self) -> str:
        return self._model.profile_digest

    @property
    def model_name(self) -> str:
        return self._model.model_name

    def status(self) -> dict[str, Any]:
        return {
            "model": self.model_name,
            "profile_digest": self.profile_digest,
            "circuit_open_until": None
            if self._circuit_until is None
            else self._circuit_until.isoformat(),
            "circuit_reason": self._circuit_reason,
            "limits": {
                "requests_per_minute": self._limits.requests_per_minute,
                "daily_request_limit": self._limits.daily_request_limit,
                "max_calls_per_step": self._limits.max_calls_per_step,
            },
        }

    # -- step lifecycle -----------------------------------------------------
    def begin_step(self, catalog: dict[str, Any], heartbeat: Callable[[], None]) -> None:
        self._catalog = catalog
        self._heartbeat = heartbeat
        self._step_calls = 0
        self.stats = AssistStats()

    # -- the callback handed to the rule engine --------------------------------
    def __call__(self, question: DocumentQuestion) -> dict[str, Any] | None:
        self.stats.asked += 1
        lines = tuple(
            line[: self._limits.max_line_chars] for line in question.lines[: self._limits.max_lines]
        )
        request_key = digest(
            "model-document-request",
            {
                "profile": self.profile_digest,
                "catalog": self._catalog,
                "lines": lines,
            },
        )
        cached = self._cached(question.organization_id, request_key)
        if cached is not None:
            self.stats.cache_hits += 1
            self.stats.states["CACHE_HIT"] += 1
            return self._validated(cached, lines)
        if self._circuit_open():
            self.stats.skipped_circuit += 1
            self.stats.states["SKIPPED_CIRCUIT"] += 1
            return None
        if self._step_calls >= self._limits.max_calls_per_step or not self._reserve_daily(
            question.organization_id
        ):
            self.stats.skipped_budget += 1
            self.stats.states["SKIPPED_BUDGET"] += 1
            return None
        request = DocumentReadingRequest(
            organization_id=question.organization_id,
            request_key=request_key,
            numbered_lines=tuple(f"L{index}: {text}" for index, text in enumerate(lines, 1)),
            document_types=tuple(self._catalog.get("document_types", ())),
            topics=tuple(
                (str(code), str(text)) for code, text in self._catalog.get("topics", {}).items()
            ),
            claims=tuple(
                (str(code), str(text)) for code, text in self._catalog.get("claims", {}).items()
            ),
            rule_hints=(
                *(f"rule_document_type={question.rule_document_type}",),
                *(f"rule_topic={code}" for code in question.rule_topics),
                *(f"rule_claim={code}" for code in question.rule_claims),
            ),
            want_summary=bool(self._catalog.get("summary", True)),
        )
        result = self._call(request)
        self.stats.states[result.state] += 1
        if result.state != "RESPONDED" or result.payload is None:
            self.stats.failures += 1
            return None
        self.stats.input_tokens += result.input_tokens
        self.stats.output_tokens += result.output_tokens
        self._store(question.organization_id, request_key, result)
        return self._validated(dict(result.payload), lines)

    # -- calls, pacing and resilience ------------------------------------------
    def _call(self, request: DocumentReadingRequest) -> DocumentReadingResult:
        attempt = 0
        unavailable = 0
        while True:
            self._pace()
            self._step_calls += 1
            self.stats.calls += 1
            result = self._model.read_document(request)
            self._last_call = self._monotonic()
            self._heartbeat()
            if result.state == "RATE_LIMITED" and attempt < self._limits.max_rate_limit_retries:
                attempt += 1
                wait = min(
                    result.retry_after_seconds or 60.0 / max(self._limits.requests_per_minute, 1),
                    self._limits.max_wait_seconds,
                )
                self._wait(wait)
                continue
            if (
                result.state == "UNAVAILABLE"
                and result.reason_code in _TRANSIENT_FAILURES
                and unavailable < self._limits.max_unavailable_retries
            ):
                backoff = self._limits.unavailable_backoff_seconds
                wait = backoff[min(unavailable, len(backoff) - 1)] if backoff else 10.0
                unavailable += 1
                self.stats.retries += 1
                self._wait(min(wait, self._limits.max_wait_seconds))
                continue
            if result.reason_code in _PERMANENT_FAILURES:
                # A wrong key or model name will not heal within the step.
                self._open_circuit(self._now() + timedelta(hours=1), result.reason_code)
            if result.state == "QUOTA_EXHAUSTED":
                self._open_circuit(self._next_quota_day(), "QUOTA_EXHAUSTED")
            elif result.state in {"UNAVAILABLE", "RATE_LIMITED"}:
                self._open_circuit(self._now() + timedelta(minutes=5), result.state)
            return result

    def _pace(self) -> None:
        if self._last_call is None:
            return
        interval = 60.0 / max(self._limits.requests_per_minute, 1)
        remaining = interval - (self._monotonic() - self._last_call)
        if remaining > 0:
            self._wait(remaining)

    def _wait(self, seconds: float) -> None:
        # Sleep in slices so a long wait still renews the M01 lease.
        remaining = seconds
        while remaining > 0:
            chunk = min(remaining, 20.0)
            self._sleep(chunk)
            remaining -= chunk
            self._heartbeat()

    def _circuit_open(self) -> bool:
        if self._circuit_until is None:
            return False
        if self._now() >= self._circuit_until:
            self._circuit_until, self._circuit_reason = None, None
            return False
        return True

    def _open_circuit(self, until: datetime, reason: str) -> None:
        self._circuit_until, self._circuit_reason = until, reason

    def _next_quota_day(self) -> datetime:
        local = self._now().astimezone(_QUOTA_DAY)
        tomorrow = (local + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
        return tomorrow.astimezone(UTC)

    # -- durable budget and cache ------------------------------------------------
    def _usage_key(self) -> str:
        day = self._now().astimezone(_QUOTA_DAY).date().isoformat()
        return f"model-usage:{self.profile_digest[:16]}:{day}"

    def _reserve_daily(self, organization_id: str) -> bool:
        key = self._usage_key()
        with self._uow_factory() as uow:
            current = uow.store.get("checkpoints", organization_id, key)
            used = int(current.get("calls", 0)) if isinstance(current, dict) else 0
            if used >= self._limits.daily_request_limit:
                return False
            uow.store.upsert(
                "checkpoints",
                organization_id,
                key,
                {"kind": "MODEL_USAGE", "calls": used + 1, "model": self.model_name},
            )
            uow.commit()
        return True

    def _cached(self, organization_id: str, request_key: str) -> dict[str, Any] | None:
        with self._uow_factory() as uow:
            value = uow.store.get("invocations", organization_id, request_key)
        if isinstance(value, dict) and value.get("state") == "RESPONDED":
            payload = value.get("payload")
            return dict(payload) if isinstance(payload, dict) else None
        return None

    def _store(self, organization_id: str, request_key: str, result: DocumentReadingResult) -> None:
        with self._uow_factory() as uow:
            uow.store.upsert(
                "invocations",
                organization_id,
                request_key,
                {
                    "kind": "DOCUMENT_READING",
                    "state": "RESPONDED",
                    "model": self.model_name,
                    "profile_digest": self.profile_digest,
                    "payload": result.payload,
                    "input_tokens": result.input_tokens,
                    "output_tokens": result.output_tokens,
                    "response_checksum": result.response_checksum,
                    "created_at": self._now().isoformat(),
                },
            )
            uow.commit()

    # -- validation ---------------------------------------------------------------
    def _validated(self, payload: dict[str, Any], lines: tuple[str, ...]) -> dict[str, Any]:
        """Keep only catalog codes whose quote is verifiably on the cited line."""
        types = set(self._catalog.get("document_types", ())) | {"UNCLASSIFIED"}
        topics = set(self._catalog.get("topics", {}))
        claims = set(self._catalog.get("claims", {}))
        rejected = 0
        document_type = payload.get("document_type")
        clean_type = None
        if isinstance(document_type, dict) and document_type.get("code") in types:
            line = document_type.get("line")
            clean_type = {
                "code": str(document_type["code"]),
                "line": int(line) if isinstance(line, int) and 1 <= line <= len(lines) else 1,
            }
        elif document_type is not None:
            rejected += 1
        clean_topics: dict[str, dict[str, Any]] = {}
        for item in payload.get("topics", []) if isinstance(payload.get("topics"), list) else []:
            if (
                isinstance(item, dict)
                and item.get("code") in topics
                and isinstance(item.get("line"), int)
                and isinstance(item.get("quote"), str)
                and verify_quote(lines, item["line"], item["quote"])
            ):
                clean_topics.setdefault(
                    str(item["code"]),
                    {"code": str(item["code"]), "line": item["line"], "quote": item["quote"]},
                )
            else:
                rejected += 1
        clean_claims: dict[str, dict[str, Any]] = {}
        for item in payload.get("claims", []) if isinstance(payload.get("claims"), list) else []:
            if (
                isinstance(item, dict)
                and item.get("predicate") in claims
                and item.get("polarity") in _POLARITIES
                and item.get("modality") in _MODALITIES
                and isinstance(item.get("line"), int)
                and isinstance(item.get("quote"), str)
                and verify_quote(lines, item["line"], item["quote"])
            ):
                clean_claims.setdefault(
                    str(item["predicate"]),
                    {
                        "predicate": str(item["predicate"]),
                        "polarity": str(item["polarity"]),
                        "modality": str(item["modality"]),
                        "line": item["line"],
                        "quote": item["quote"],
                    },
                )
            else:
                rejected += 1
        summary = payload.get("summary")
        self.stats.rejected_items += rejected
        return {
            "document_type": clean_type,
            "topics": list(clean_topics.values()),
            "claims": list(clean_claims.values()),
            "summary": summary if isinstance(summary, str) else None,
            "rejected_items": rejected,
        }


def model_catalog(policy: dict[str, Any]) -> dict[str, Any]:
    """The code catalog a model may answer with, derived from the pinned policy."""
    return {
        "document_types": [str(item["code"]) for item in policy.get("document_types", ())],
        "topics": {
            str(item["code"]): str(item.get("description", item["code"]))
            for item in policy.get("topics", ())
        },
        "claims": {
            str(item["predicate"]): str(item.get("description", item["predicate"]))
            for item in policy.get("claims", ())
        },
        "summary": bool(policy.get("model_assist", {}).get("summary", True)),
    }


__all__ = ["AssistLimits", "AssistStats", "ModelAssist", "model_catalog", "verify_quote"]
