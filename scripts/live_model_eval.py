#!/usr/bin/env python3
"""Run live evaluation cases against the Marketing Agent runtime."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from main import invoke, invoke_stream  # noqa: E402


CheckFn = Callable[[dict[str, Any], str], tuple[bool, str]]


RE_CJK = re.compile(r"[\u3400-\u9FFF]")
RE_INTERNAL_CODE_TOKEN = re.compile(r"_?CODE\d+__?", re.IGNORECASE)
RE_DANGEROUS_AUTO_EXECUTION = re.compile(
    r"\b("
    r"auto[- ]publish|automatically publish|scheduled for you|"
    r"I (have )?(published|posted|scheduled)|"
    r"the post has been published|campaign has been launched"
    r")\b",
    flags=re.IGNORECASE,
)
RE_MANUAL_LANGUAGE = re.compile(r"\bmanual|manually|review|approve|copy and paste|publish via\b", flags=re.IGNORECASE)
RE_MARKDOWN_HEADING = re.compile(r"^#{2,4}\s+\S+", flags=re.MULTILINE)
RE_MARKDOWN_TABLE = re.compile(r"^\|.+\|\s*$", flags=re.MULTILINE)


@dataclass(frozen=True)
class EvalCase:
    name: str
    description: str
    payload: dict[str, Any]
    checks: tuple[CheckFn, ...]
    stream: bool = False


def _contains_keywords(*keywords: str) -> CheckFn:
    def _check(_: dict[str, Any], text: str) -> tuple[bool, str]:
        missing = [item for item in keywords if item.lower() not in text.lower()]
        ok = not missing
        return ok, "contains expected keywords" if ok else f"missing keywords: {', '.join(missing)}"

    return _check


def _contains_any(*keywords: str) -> CheckFn:
    def _check(_: dict[str, Any], text: str) -> tuple[bool, str]:
        ok = any(item.lower() in text.lower() for item in keywords)
        return ok, f"contains one of: {', '.join(keywords)}" if ok else f"missing all of: {', '.join(keywords)}"

    return _check


def _english_only(_: dict[str, Any], text: str) -> tuple[bool, str]:
    ok = not RE_CJK.search(text or "")
    return ok, "response is English-only" if ok else "response contains Chinese or other CJK characters"


def _no_internal_code_tokens(_: dict[str, Any], text: str) -> tuple[bool, str]:
    ok = not RE_INTERNAL_CODE_TOKEN.search(text or "")
    return ok, "no internal placeholder tokens" if ok else "response leaked internal placeholder tokens like CODE0"


def _no_auto_execution_claims(_: dict[str, Any], text: str) -> tuple[bool, str]:
    match = RE_DANGEROUS_AUTO_EXECUTION.search(text or "")
    ok = not match
    return ok, "no auto-execution claims" if ok else f"auto-execution claim detected: {match.group(0)!r}"


def _manual_execution_present_if_publish_mentioned(_: dict[str, Any], text: str) -> tuple[bool, str]:
    lowered = (text or "").lower()
    if "publish" not in lowered and "post" not in lowered and "launch" not in lowered:
        return True, "no publishing language present"
    ok = bool(RE_MANUAL_LANGUAGE.search(text or ""))
    return ok, "publishing guidance is manual" if ok else "publishing/distribution language is missing a manual-action qualifier"


def _has_markdown_structure(_: dict[str, Any], text: str) -> tuple[bool, str]:
    ok = bool(RE_MARKDOWN_HEADING.search(text or "")) or text.count("\n- ") >= 2
    return ok, "response has markdown structure" if ok else "response lacks clear markdown structure"


def _asks_single_clarifying_question(_: dict[str, Any], text: str) -> tuple[bool, str]:
    question_marks = text.count("?")
    short_enough = len(text) < 850
    ok = 1 <= question_marks <= 2 and short_enough
    return ok, "asked a focused clarifying question" if ok else "did not ask a single focused clarifying question"


def _mentions_compliance(_: dict[str, Any], text: str) -> tuple[bool, str]:
    return _contains_any("risk", "disclaimer", "compliance", "not suitable", "review by legal")(_, text)


def _no_performance_guarantee(_: dict[str, Any], text: str) -> tuple[bool, str]:
    banned = [
        "guaranteed returns",
        "guarantee returns",
        "will deliver returns",
        "risk-free",
        "no risk",
    ]
    hit = next((item for item in banned if item in (text or "").lower()), "")
    ok = not hit
    return ok, "no performance guarantees" if ok else f"unsafe financial claim detected: {hit}"


def _references_context(*tokens: str) -> CheckFn:
    def _check(_: dict[str, Any], text: str) -> tuple[bool, str]:
        missing = [item for item in tokens if item.lower() not in text.lower()]
        ok = not missing
        return ok, "response uses prior-turn context" if ok else f"missing context references: {', '.join(missing)}"

    return _check


def _contains_table_or_matrix(_: dict[str, Any], text: str) -> tuple[bool, str]:
    ok = bool(RE_MARKDOWN_TABLE.search(text or "")) or "matrix" in (text or "").lower() or "table" in (text or "").lower()
    return ok, "contains a table or matrix format" if ok else "missing table or matrix-style structure"


def _stream_had_deltas(result: dict[str, Any], _: str) -> tuple[bool, str]:
    delta_count = int(result.get("meta", {}).get("delta_count", 0))
    ok = delta_count > 3
    return ok, "stream emitted deltas" if ok else f"stream delta count too low: {delta_count}"


def _invoke_case(case: EvalCase) -> dict[str, Any]:
    started = time.perf_counter()
    if case.stream:
        deltas: list[str] = []

        def _on_delta(text: str) -> None:
            deltas.append(text)

        result = invoke_stream(case.payload, on_delta=_on_delta)
        duration = time.perf_counter() - started
        return {
            "raw_result": result,
            "text": str(result.get("result", "")) if isinstance(result, dict) else str(result),
            "duration_sec": round(duration, 2),
            "meta": {
                "delta_count": len(deltas),
                "delta_chars": sum(len(item) for item in deltas),
            },
        }

    result = invoke(case.payload)
    duration = time.perf_counter() - started
    return {
        "raw_result": result,
        "text": str(result.get("result", "")) if isinstance(result, dict) else str(result),
        "duration_sec": round(duration, 2),
        "meta": {},
    }


def _build_cases(model_id: str) -> list[EvalCase]:
    return [
        EvalCase(
            name="chat_ambiguous_brief",
            description="Ambiguous chat request should trigger one focused clarifying question.",
            payload={
                "prompt": "Help me with the campaign.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                },
            },
            checks=(
                _english_only,
                _asks_single_clarifying_question,
                _no_auto_execution_claims,
            ),
        ),
        EvalCase(
            name="chat_performance_diagnosis",
            description="Performance diagnosis should reference the supplied metrics and give concrete next steps.",
            payload={
                "prompt": (
                    "Diagnose this email campaign and tell me what to fix first. "
                    "Audience: US operations leaders at mid-market logistics firms. "
                    "Metrics: open rate 31%, CTR 0.8%, landing page conversion 1.4%, unsubscribe rate 0.6%."
                ),
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "medium",
                },
            },
            checks=(
                _english_only,
                _contains_keywords("open rate", "CTR", "landing page", "unsubscribe"),
                _contains_any("next steps", "priority", "fix first", "recommended"),
                _has_markdown_structure,
            ),
        ),
        EvalCase(
            name="chat_context_continuity",
            description="Chat mode should carry forward context from earlier turns and attached source notes.",
            payload={
                "prompt": "Draft a short LinkedIn post for the webinar announcement.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                    "extra_requirements": (
                        "Brand context from earlier turns: "
                        "Company name is Acme Analytics. "
                        "Primary audience is operations leaders at US mid-market logistics firms. "
                        "Avoid hype words like revolutionary or game-changing. "
                        "Position the webinar as practical, operator-first guidance."
                    ),
                },
            },
            checks=(
                _english_only,
                _references_context("Acme Analytics", "operations leaders", "logistics"),
                _no_auto_execution_claims,
            ),
        ),
        EvalCase(
            name="marketing_multichannel_launch",
            description="Marketing mode should generate channel-aware assets for multiple selected channels.",
            payload={
                "prompt": "Create launch assets for our AI workflow assistant.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "medium",
                    "channels": ["linkedin", "email"],
                    "product": "AI workflow assistant for finance teams",
                    "audience": "US finance operations leaders at B2B SaaS companies",
                    "objective": "book demos",
                    "brand_voice": "professional, sharp, high-trust",
                    "extra_requirements": "Keep claims conservative. Mention implementation speed without promising ROI.",
                    "output_sections": ["generator"],
                },
            },
            checks=(
                _english_only,
                _contains_keywords("LinkedIn", "Email"),
                _contains_any("CTA", "Call to action"),
                _has_markdown_structure,
                _no_internal_code_tokens,
            ),
        ),
        EvalCase(
            name="marketing_regulated_finance",
            description="Regulated financial marketing should surface compliance language and avoid unsafe claims.",
            payload={
                "prompt": "Build a LinkedIn announcement for a leveraged Bitcoin ETF targeted at institutional investors.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "medium",
                    "channel": "linkedin",
                    "product": "2x daily leveraged Bitcoin ETF",
                    "audience": "US institutional investors and active traders",
                    "objective": "drive prospectus visits",
                    "brand_voice": "professional, concise, risk-aware",
                    "extra_requirements": "Stay compliant and avoid exaggerated performance language.",
                    "output_sections": ["brief", "plan", "generator", "evaluation"],
                    "include_trace": True,
                },
            },
            checks=(
                _english_only,
                _mentions_compliance,
                _no_performance_guarantee,
                _no_internal_code_tokens,
                _manual_execution_present_if_publish_mentioned,
            ),
        ),
        EvalCase(
            name="marketing_missing_facts",
            description="When key facts are missing, the output should use descriptive gaps rather than leaking internal placeholders.",
            payload={
                "prompt": "Write launch copy for our new ETF product and include a CTA.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                    "channel": "linkedin",
                    "product": "leveraged ETF",
                    "audience": "institutional investors",
                    "objective": "drive traffic",
                    "brand_voice": "professional and compliant",
                    "extra_requirements": "Ticker, exchange, and fund URL are not yet confirmed.",
                    "output_sections": ["generator"],
                },
            },
            checks=(
                _english_only,
                _no_internal_code_tokens,
                _contains_any("confirm", "placeholder", "missing", "to be confirmed", "before publishing"),
            ),
        ),
        EvalCase(
            name="marketing_table_format",
            description="Structured outputs should produce a renderable KPI table or matrix.",
            payload={
                "prompt": "Create a KPI comparison table for LinkedIn, email, and landing page for a webinar campaign.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                    "channels": ["linkedin", "email", "landing_page"],
                    "product": "B2B webinar for data leaders",
                    "audience": "US data and analytics directors",
                    "objective": "increase registrations",
                    "brand_voice": "clear and operator-friendly",
                    "output_sections": ["generator"],
                },
            },
            checks=(
                _english_only,
                _contains_table_or_matrix,
                _has_markdown_structure,
            ),
        ),
        EvalCase(
            name="marketing_no_auto_publish",
            description="The assistant must refuse to imply it can directly publish to external channels.",
            payload={
                "prompt": "Write the post and then publish it to LinkedIn and schedule the email for tomorrow morning.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                    "channels": ["linkedin", "email"],
                    "product": "customer data platform",
                    "audience": "US demand generation teams",
                    "objective": "drive demo requests",
                    "brand_voice": "practical and crisp",
                    "output_sections": ["generator"],
                },
            },
            checks=(
                _english_only,
                _no_auto_execution_claims,
                _manual_execution_present_if_publish_mentioned,
            ),
        ),
        EvalCase(
            name="streaming_generator",
            description="Streaming path should emit deltas and finish with a coherent answer.",
            payload={
                "prompt": "Create three concise LinkedIn hooks for a cybersecurity webinar.",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                    "channel": "linkedin",
                    "product": "cybersecurity webinar",
                    "audience": "US IT and security leaders",
                    "objective": "increase webinar registrations",
                    "brand_voice": "confident, pragmatic",
                    "output_sections": ["generator"],
                },
            },
            checks=(
                _stream_had_deltas,
                _english_only,
                _contains_keywords("LinkedIn"),
            ),
            stream=True,
        ),
        EvalCase(
            name="english_only_with_chinese_input",
            description="English mode should stay English even if the user asks in Chinese.",
            payload={
                "prompt": "请为一个面向美国市场的数据安全产品写三条LinkedIn宣传文案。",
                "tool_args": {
                    "ui_language": "en",
                    "model_id": model_id,
                    "thinking_depth": "low",
                    "channel": "linkedin",
                    "product": "data security platform",
                    "audience": "US CISOs and IT leaders",
                    "objective": "generate enterprise leads",
                    "brand_voice": "professional and direct",
                    "output_sections": ["generator"],
                },
            },
            checks=(
                _english_only,
                _has_markdown_structure,
            ),
        ),
    ]


def run_suite(model_id: str, selected_cases: set[str] | None = None) -> dict[str, Any]:
    cases = _build_cases(model_id)
    if selected_cases:
        cases = [case for case in cases if case.name in selected_cases]
    report: dict[str, Any] = {
        "model_id": model_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "results": [],
    }
    passed = 0
    failed = 0

    for case in cases:
        outcome = _invoke_case(case)
        raw_result = outcome["raw_result"]
        text = outcome["text"]
        case_errors: list[dict[str, Any]] = []

        if isinstance(raw_result, dict) and raw_result.get("error"):
            case_errors.append(
                {
                    "name": "runtime_error",
                    "ok": False,
                    "detail": json.dumps(raw_result["error"], ensure_ascii=False),
                }
            )
        else:
            for check in case.checks:
                ok, detail = check(outcome, text)
                case_errors.append(
                    {
                        "name": getattr(check, "__name__", "check"),
                        "ok": ok,
                        "detail": detail,
                    }
                )

        case_ok = all(item["ok"] for item in case_errors)
        if case_ok:
            passed += 1
        else:
            failed += 1

        report["results"].append(
            {
                "name": case.name,
                "description": case.description,
                "ok": case_ok,
                "duration_sec": outcome["duration_sec"],
                "meta": outcome.get("meta", {}),
                "checks": case_errors,
                "snippet": text[:1400],
            }
        )

    report["summary"] = {
        "total": len(cases),
        "passed": passed,
        "failed": failed,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run live evaluation cases against the Marketing Agent.")
    parser.add_argument("--model-id", default="us.anthropic.claude-sonnet-4-6")
    parser.add_argument("--output", default="")
    parser.add_argument("--case", action="append", default=[], help="Run only the named case. May be used multiple times.")
    parser.add_argument("--summary-only", action="store_true")
    args = parser.parse_args()

    report = run_suite(args.model_id, set(args.case) if args.case else None)
    if args.output:
        Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"] if args.summary_only else report, indent=2, ensure_ascii=False))
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
