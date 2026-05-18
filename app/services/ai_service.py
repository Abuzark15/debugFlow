from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

import google.generativeai as genai

from app.core.config import get_settings
from app.models.analyze_models import AnalyzeRequest, AnalyzeResult, Severity
from app.prompts.debug_prompt import build_debug_prompt
from app.utils.logger import get_logger

logger = get_logger(__name__)


class AIServiceError(RuntimeError):
    pass


@dataclass(frozen=True)
class _GeminiOutput:
    raw_text: str
    parsed: Dict[str, Any]


class AIService:
    """
    Business logic: transform a request into a structured debugging report.

    Notes:
    - google-generativeai is synchronous; we run calls in a thread to keep async endpoints responsive.
    - The output is validated against AnalyzeResult to ensure a stable API contract.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        if not self._settings.gemini_api_key:
            raise AIServiceError("GEMINI_API_KEY is not configured.")

        genai.configure(api_key=self._settings.gemini_api_key)
        self._model = genai.GenerativeModel(self._settings.gemini_model)

    async def analyze(self, payload: AnalyzeRequest) -> AnalyzeResult:
        prompt = build_debug_prompt(
            error=payload.error,
            language=payload.language,
            framework=payload.framework,
            code=payload.code,
            context=payload.context,
        )

        # Execute the blocking SDK call in a worker thread.
        output = await asyncio.to_thread(self._generate, prompt)

        # Convert to pydantic model (validates schema + severity enum).
        try:
            return AnalyzeResult.model_validate(output.parsed)
        except Exception as exc:  # noqa: BLE001 - surface as AI parsing failure
            logger.warning(
                "Failed to validate AI response. raw=%s parsed=%s err=%s",
                output.raw_text,
                output.parsed,
                exc,
            )
            raise AIServiceError("AI returned an invalid response format.") from exc

    def _generate(self, prompt: str) -> _GeminiOutput:
        try:
            response = self._model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.2,
                    "top_p": 0.9,
                    "max_output_tokens": 1024,
                },
            )
        except Exception as exc:  # noqa: BLE001
            # Keep API responses generic, but log underlying errors for debugging.
            logger.exception("Gemini API call failed: %s", exc)
            if self._settings.debug:
                raise AIServiceError(f"Failed to call Gemini API: {type(exc).__name__}: {exc}") from exc
            raise AIServiceError("Failed to call Gemini API.") from exc

        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise AIServiceError("Gemini returned an empty response.")

        try:
            parsed = _safe_json_extract(raw_text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to parse Gemini JSON output: %s", raw_text)
            raise AIServiceError("AI response was not valid JSON.") from exc
        _normalize_result(parsed)
        return _GeminiOutput(raw_text=raw_text, parsed=parsed)


def _safe_json_extract(text: str) -> Dict[str, Any]:
    """
    Extract a JSON object from model output.

    Handles common cases:
    - fenced code blocks ```json ... ```
    - leading/trailing prose
    """
    # Prefer fenced JSON block if present.
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    candidate = fence.group(1).strip() if fence else text.strip()

    # If the text contains additional prose, try to isolate the first JSON object.
    if not candidate.startswith("{"):
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = candidate[start : end + 1]

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # Last attempt: find the outermost braces in the original text.
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _normalize_result(obj: Dict[str, Any]) -> None:
    """
    Ensure required keys exist and are properly typed (best-effort),
    so that small model deviations don't break the API.
    """
    obj.setdefault("summary", "")
    obj.setdefault("root_cause", "")
    obj.setdefault("severity", Severity.medium.value)
    obj.setdefault("explanation", "")
    obj.setdefault("suggested_fix", "")
    obj.setdefault("improved_code", None)
    obj.setdefault("best_practices", [])

    # Normalize severity string.
    severity = str(obj.get("severity", "")).lower().strip()
    if severity not in {s.value for s in Severity}:
        obj["severity"] = Severity.medium.value
    else:
        obj["severity"] = severity

    # best_practices should be a list of strings.
    bp = obj.get("best_practices")
    if isinstance(bp, str):
        obj["best_practices"] = [bp]
    elif isinstance(bp, list):
        obj["best_practices"] = [str(x) for x in bp if str(x).strip()]
    else:
        obj["best_practices"] = []
