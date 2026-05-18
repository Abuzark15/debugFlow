from __future__ import annotations

from enum import Enum
from typing import Any, List, Optional

from pydantic import BaseModel, Field, field_validator


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class AnalyzeRequest(BaseModel):
    error: str = Field(..., min_length=1, description="Error log / message captured by the VS Code extension.")
    language: Optional[str] = Field(default=None, description="Programming language (e.g., python, javascript).")
    framework: Optional[str] = Field(default=None, description="Framework/runtime (e.g., react, fastapi, node).")
    code: Optional[str] = Field(default=None, description="Relevant code snippet, if available.")
    context: Optional[str] = Field(
        default=None,
        description="Optional additional context (workspace summary, command line, dependency files, etc.).",
    )

    @field_validator("error")
    @classmethod
    def strip_error(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("error must not be empty.")
        return v


class AnalyzeResult(BaseModel):
    summary: str = Field(..., description="Short summary of the most likely issue.")
    root_cause: str = Field(..., description="Most likely root cause.")
    severity: Severity = Field(..., description="Estimated severity.")
    explanation: str = Field(..., description="Clear explanation suitable for developers.")
    suggested_fix: str = Field(..., description="Actionable fix steps.")
    improved_code: Optional[str] = Field(default=None, description="Improved code example, when possible.")
    best_practices: List[str] = Field(default_factory=list, description="Relevant best practices.")


class AnalyzeResponse(BaseModel):
    success: bool = True
    data: AnalyzeResult


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Any] = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail
