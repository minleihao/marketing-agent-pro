#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _load_runtime_invoke():
    module_path = SRC_DIR / "main.py"
    spec = importlib.util.spec_from_file_location("novared_sample_refresh_main", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load runtime module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    invoke_fn = getattr(module, "invoke", None)
    if not callable(invoke_fn):
        raise RuntimeError("Runtime module does not expose invoke()")
    return invoke_fn


invoke = _load_runtime_invoke()


SAMPLE_CHAT_CONFIGS: dict[str, dict[str, Any]] = {
    "Sample Marketing Chat": {
        "prompt": "Create a launch-ready marketing package for a B2B analytics platform aimed at operations leaders.",
        "channel": "email",
        "channels": ["email", "linkedin"],
        "product": "B2B analytics platform",
        "audience": "operations leaders",
        "objective": "launch the product with channel-ready messaging that feels credible and practical",
        "brand_voice": "credible, practical, professional",
        "thinking_depth": "medium",
        "ui_language": "en",
        "output_sections": ["generator"],
        "extra_requirements": (
            "Include both email and LinkedIn guidance. "
            "Keep the answer concise but concrete, and avoid hype or inflated claims."
        ),
    },
    "Sample General Chat": {
        "prompt": (
            "I run a weekly marketing leadership sync for a lean US SaaS team covering demand gen, lifecycle, "
            "content, and product marketing. Give me a practical 45-minute agenda that keeps the meeting "
            "decision-oriented, includes timing and owners, and show a simple scorecard we can reuse every week."
        ),
        "thinking_depth": "medium",
        "ui_language": "en",
        "extra_requirements": (
            "Answer as a practical marketing operator. Include a reusable agenda, an async pre-read, a simple scorecard "
            "template, and facilitator notes. Keep the tone crisp, executive, and directly usable."
        ),
    },
}


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Refresh sample chats with live model outputs.")
    parser.add_argument(
        "--sqlite-path",
        default="data/webapp.db",
        help="Path to the local SQLite database (default: data/webapp.db).",
    )
    return parser.parse_args()


def _json_loads(raw: str | None, fallback: Any) -> Any:
    if raw is None or raw == "":
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


def _build_brand_kb_context(conn: sqlite3.Connection, kb_key: str | None, kb_version: int | None) -> str:
    if not kb_key or kb_version is None:
        return ""
    row = conn.execute(
        """
        SELECT kb_key, kb_name, version, brand_voice, positioning_json, glossary_json,
               forbidden_words_json, required_terms_json, claims_policy_json, examples_json, notes
        FROM brand_kb_versions
        WHERE kb_key = ? AND version = ?
        """,
        (kb_key, kb_version),
    ).fetchone()
    if not row:
        return ""

    parts = [
        "Shared brand knowledge context (apply when relevant):",
        f"- Knowledge Base: {row['kb_name']} (key={row['kb_key']}, version={row['version']})",
    ]
    if row["brand_voice"]:
        parts.append(f"- Brand voice: {row['brand_voice']}")

    positioning = _json_loads(row["positioning_json"], {})
    if positioning:
        parts.append(f"- Positioning: {json.dumps(positioning, ensure_ascii=False)}")
    glossary = _json_loads(row["glossary_json"], [])
    if glossary:
        parts.append(f"- Glossary: {json.dumps(glossary, ensure_ascii=False)}")
    forbidden_words = _json_loads(row["forbidden_words_json"], [])
    if forbidden_words:
        parts.append(f"- Forbidden words: {json.dumps(forbidden_words, ensure_ascii=False)}")
    required_terms = _json_loads(row["required_terms_json"], [])
    if required_terms:
        parts.append(f"- Required terms: {json.dumps(required_terms, ensure_ascii=False)}")
    claims_policy = _json_loads(row["claims_policy_json"], {})
    if claims_policy:
        parts.append(f"- Claims policy: {json.dumps(claims_policy, ensure_ascii=False)}")
    examples = _json_loads(row["examples_json"], None)
    if examples:
        parts.append(f"- Examples: {json.dumps(examples, ensure_ascii=False)}")
    if row["notes"]:
        parts.append(f"- Notes: {row['notes']}")
    return "\n".join(parts)


def _condense_history_text(value: Any) -> str:
    return " ".join(str(value or "").split()).strip()


def _format_output_sections_for_history(output_sections: Any) -> str:
    label_map = {
        "brief": "Brief",
        "plan": "Plan",
        "generator": "Marketing Content",
        "evaluation": "Evaluator",
    }
    values: list[str] = []
    if isinstance(output_sections, list):
        for item in output_sections:
            key = str(item or "").strip().lower()
            if not key:
                continue
            values.append(label_map.get(key, key.replace("_", " ").title()))
    return ", ".join(values)


def _format_sample_user_message(title: str, config: dict[str, Any], fallback_prompt: str) -> str:
    if title != "Sample Marketing Chat":
        return fallback_prompt

    sections = [
        ("Prompt", _condense_history_text(config.get("prompt") or fallback_prompt)),
        ("Channels", ", ".join([str(item).strip() for item in config.get("channels", []) if str(item).strip()])),
        ("Product", _condense_history_text(config.get("product"))),
        ("Audience", _condense_history_text(config.get("audience"))),
        ("Objective", _condense_history_text(config.get("objective"))),
        ("Brand Voice", _condense_history_text(config.get("brand_voice"))),
        ("Extra Requirements", _condense_history_text(config.get("extra_requirements"))),
        ("Output Sections", _format_output_sections_for_history(config.get("output_sections"))),
    ]
    lines = ["## Marketing Request", ""]
    for label, value in sections:
        if not value:
            continue
        lines.extend([f"**{label}**", value, ""])
    return "\n".join(lines).strip()


def _load_sample_row(conn: sqlite3.Connection, title: str) -> sqlite3.Row:
    row = conn.execute(
        """
        SELECT c.id, c.title, c.model_id, c.kb_key, c.kb_version, u.id AS user_message_id, u.content AS user_content
        FROM conversations c
        JOIN messages u ON u.conversation_id = c.id AND u.role = 'user'
        WHERE c.title = ?
        ORDER BY u.id ASC
        LIMIT 1
        """,
        (title,),
    ).fetchone()
    if not row:
        raise RuntimeError(f"Sample conversation not found: {title}")
    return row


def _generate_output(conn: sqlite3.Connection, row: sqlite3.Row, config: dict[str, Any]) -> str:
    extra_parts: list[str] = []
    extra_text = str(config.get("extra_requirements") or "").strip()
    if extra_text:
        extra_parts.append(extra_text)
    kb_context = _build_brand_kb_context(conn, row["kb_key"], row["kb_version"])
    if kb_context:
        extra_parts.append(kb_context)

    tool_args = {
        "channel": config.get("channel"),
        "channels": config.get("channels"),
        "product": config.get("product"),
        "audience": config.get("audience"),
        "objective": config.get("objective"),
        "brand_voice": config.get("brand_voice"),
        "ui_language": config.get("ui_language", "en"),
        "output_sections": config.get("output_sections"),
        "model_id": row["model_id"],
        "thinking_depth": config.get("thinking_depth", "low"),
        "include_trace": False,
        "extra_requirements": "\n\n".join(extra_parts) if extra_parts else None,
    }
    prompt = str(config.get("prompt") or row["user_content"]).strip()
    payload = {
        "prompt": prompt,
        "tool_args": tool_args,
    }
    response = invoke(payload)
    if not isinstance(response, dict):
        raise RuntimeError(f"Unexpected response type for {row['title']}: {type(response)}")
    if "error" in response:
        raise RuntimeError(f"Model call failed for {row['title']}: {response['error']}")
    result = str(response.get("result") or "").strip()
    if not result:
        raise RuntimeError(f"Empty model output for {row['title']}")
    if "Local Fallback Mode" in result:
        raise RuntimeError(f"Credential fallback detected for {row['title']}; refusing to save fallback text")
    return result


def _rewrite_conversation(
    conn: sqlite3.Connection,
    conversation_id: int,
    assistant_text: str,
    model_id: str,
    *,
    user_text: str | None = None,
) -> None:
    now = now_utc_iso()
    user_rows = conn.execute(
        "SELECT id FROM messages WHERE conversation_id = ? AND role = 'user' ORDER BY id ASC",
        (conversation_id,),
    ).fetchall()
    if not user_rows:
        raise RuntimeError(f"No user message found for conversation {conversation_id}")
    primary_user_id = int(user_rows[0]["id"])
    extra_user_ids = [int(row["id"]) for row in user_rows[1:]]

    assistant_rows = conn.execute(
        "SELECT id FROM messages WHERE conversation_id = ? AND role = 'assistant' ORDER BY id ASC",
        (conversation_id,),
    ).fetchall()
    primary_assistant_id = int(assistant_rows[0]["id"]) if assistant_rows else None
    extra_assistant_ids = [int(row["id"]) for row in assistant_rows[1:]] if assistant_rows else []

    conn.execute("DELETE FROM orchestrator_runs WHERE conversation_id = ?", (conversation_id,))
    conn.execute("DELETE FROM conversation_memories WHERE conversation_id = ?", (conversation_id,))

    if user_text is not None:
        conn.execute(
            "UPDATE messages SET content = ?, created_at = ? WHERE id = ?",
            (user_text, now, primary_user_id),
        )

    if extra_user_ids:
        placeholders = ",".join(["?"] * len(extra_user_ids))
        conn.execute(f"DELETE FROM messages WHERE id IN ({placeholders})", tuple(extra_user_ids))
    if extra_assistant_ids:
        placeholders = ",".join(["?"] * len(extra_assistant_ids))
        conn.execute(f"DELETE FROM messages WHERE id IN ({placeholders})", tuple(extra_assistant_ids))

    if primary_assistant_id is not None:
        conn.execute(
            "UPDATE messages SET content = ?, created_at = ? WHERE id = ?",
            (assistant_text, now, primary_assistant_id),
        )
    else:
        conn.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
            (conversation_id, assistant_text, now),
        )

    conn.execute(
        "UPDATE conversations SET model_id = ?, updated_at = ? WHERE id = ?",
        (model_id, now, conversation_id),
    )


def main() -> int:
    args = parse_args()
    sqlite_path = Path(args.sqlite_path).expanduser().resolve()
    if not sqlite_path.exists():
        raise SystemExit(f"SQLite database not found: {sqlite_path}")

    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    try:
        for title, config in SAMPLE_CHAT_CONFIGS.items():
            row = _load_sample_row(conn, title)
            assistant_text = _generate_output(conn, row, config)
            user_text = _format_sample_user_message(title, config, str(config.get("prompt") or row["user_content"]))
            _rewrite_conversation(
                conn,
                int(row["id"]),
                assistant_text,
                str(row["model_id"]),
                user_text=user_text,
            )
            print(f"[updated] {title}")
            print(assistant_text[:400].strip())
            print("---")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
