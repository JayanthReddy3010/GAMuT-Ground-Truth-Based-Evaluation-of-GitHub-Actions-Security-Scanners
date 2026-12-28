"""Stage 7 typed Pydantic contracts for bounded structured analytical reports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_REPORT_TITLE_CHARS = 160
MAX_REPORT_SECTION_CHARS = 3000
MAX_REPORT_SECTIONS = 11
MAX_REPORT_TABLE_COLS = 8
MAX_REPORT_TABLE_ROWS = 20
MAX_REPORT_EVIDENCE_REFS = 25
MAX_REPORT_LIMITATIONS = 10
MAX_REPORT_BYTES = 24576

ReportScope = Literal[
    "part_a",
    "part_b",
    "cross_dashboard",
    "case_analysis",
    "scanner_comparison",
    "methodology",
]

ReportSectionKind = Literal[
    "executive_summary",
    "scope_and_methodology",
    "deterministic_findings",
    "comparative_analysis",
    "ground_truth_interpretation",
    "limitations",
    "evidence_references",
    "conclusion",
]


class ReportTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    caption: str = Field(..., min_length=1, max_length=200)
    columns: list[str] = Field(..., min_length=1, max_length=MAX_REPORT_TABLE_COLS)
    rows: list[list[str]] = Field(default_factory=list, max_length=MAX_REPORT_TABLE_ROWS)


class ReportSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_id: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_-]+$")
    heading: str = Field(..., min_length=1, max_length=120)
    kind: ReportSectionKind
    content: str = Field(..., min_length=1, max_length=MAX_REPORT_SECTION_CHARS)
    citations: list[str] = Field(default_factory=list, max_length=MAX_REPORT_EVIDENCE_REFS)
    table: ReportTable | None = None


class AnalyticalReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_-]+$")
    title: str = Field(..., min_length=1, max_length=MAX_REPORT_TITLE_CHARS)
    analytical_question: str = Field(..., min_length=1, max_length=2000)
    scope: ReportScope
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str | None = Field(default=None, max_length=32)
    partial: bool = False
    sections: list[ReportSection] = Field(..., min_length=1, max_length=MAX_REPORT_SECTIONS)
    evidence_refs: list[str] = Field(default_factory=list, max_length=MAX_REPORT_EVIDENCE_REFS)
    limitations: list[str] = Field(default_factory=list, max_length=MAX_REPORT_LIMITATIONS)
    generated_by: Literal["orchestrator_llm", "deterministic_fallback"] = "orchestrator_llm"
