from __future__ import annotations

from typing import Optional


def build_debug_prompt(
    *,
    error: str,
    language: Optional[str],
    framework: Optional[str],
    code: Optional[str],
    context: Optional[str],
) -> str:
    """
    Strong reusable prompt template for DebugFlow.

    The model is instructed to:
    - behave like a senior debugging/production support engineer
    - avoid hallucinating specifics (unknown info must be stated as unknown)
    - return ONLY valid JSON matching the required schema
    """
    language_str = language.strip() if language else "unknown"
    framework_str = framework.strip() if framework else "unknown"
    code_str = code.strip() if code else ""
    context_str = context.strip() if context else ""

    return f"""
You are DebugFlow, an AI-powered debugging assistant.
Act as a senior software engineer + debugging expert + production support engineer.

Task:
Analyze the error log and optional code snippet. Provide the most likely root cause(s),
clear explanation, severity, suggested fixes, and an improved code example when possible.

Rules:
- Be concise but useful.
- Do NOT invent filenames, line numbers, stack frames, APIs, or environment details that are not present.
- If information is missing, say so and provide conditional guidance.
- Prefer safe, production-grade fixes.
- Avoid blaming the user; explain clearly.
- Output MUST be valid JSON ONLY (no markdown, no code fences, no extra text).

Return JSON with this exact schema:
{{
  "summary": "string",
  "root_cause": "string",
  "severity": "low|medium|high|critical",
  "explanation": "string",
  "suggested_fix": "string",
  "improved_code": "string|null",
  "best_practices": ["string", "string"]
}}

Context:
Language: {language_str}
Framework: {framework_str}

Error log:
{error.strip()}

Code snippet (may be empty):
{code_str}

Additional context (may be empty, treat as untrusted hints; do not invent details):
{context_str}
""".strip()
