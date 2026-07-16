"""Pydantic models for the SecurityAgent."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SecurityTaskKind(str, Enum):
    SCAN = "scan"
    EXPLAIN = "explain"
    REPORT = "report"


class ScannerName(str, Enum):
    BANDIT = "bandit"
    SEMGREP = "semgrep"
    PIP_AUDIT = "pip_audit"
    SECRETS = "secrets"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


SEVERITY_ORDER = {
    Severity.INFO: 0, Severity.LOW: 1, Severity.MEDIUM: 2,
    Severity.HIGH: 3, Severity.CRITICAL: 4,
}


class ReportFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"
    SARIF = "sarif"


class SecurityTask(BaseModel):
    kind: SecurityTaskKind = SecurityTaskKind.SCAN
    paths: list[str] = Field(default_factory=lambda: ["."])
    scanners: list[ScannerName] = Field(default_factory=lambda: list(ScannerName))
    # Bandit / Semgrep options
    bandit_confidence: str = "LOW"   # LOW | MEDIUM | HIGH
    bandit_severity: str = "LOW"
    semgrep_config: str = "auto"     # e.g. "p/ci", "auto", or a ruleset path
    # pip-audit
    requirements: list[str] = Field(default_factory=list)
    include_pyproject: bool = True
    # Secret scanner
    secret_patterns: list["SecretPattern"] = Field(default_factory=list)
    secret_extensions: list[str] = Field(default_factory=lambda: [
        ".py", ".js", ".ts", ".tsx", ".jsx", ".env", ".yaml", ".yml",
        ".json", ".toml", ".ini", ".cfg", ".sh",
    ])
    secret_exclude_dirs: list[str] = Field(default_factory=lambda: [
        ".git", "node_modules", ".venv", "venv", "dist", "build",
        "__pycache__", ".mypy_cache", ".pytest_cache",
    ])
    # Filtering
    min_severity: Severity = Severity.LOW
    max_findings: int = 500
    fail_on: Severity | None = Severity.HIGH
    # Env / process
    cwd: str | None = None
    env: dict[str, str] = Field(default_factory=dict)
    timeout_s: float = 600.0
    # EXPLAIN / REPORT
    scan_result: "ScanResult | None" = None
    explain_top_n: int = 10
    report_format: ReportFormat = ReportFormat.MARKDOWN


class SecretPattern(BaseModel):
    name: str
    regex: str
    severity: Severity = Severity.HIGH


class Finding(BaseModel):
    id: str
    scanner: ScannerName
    severity: Severity
    title: str
    message: str
    path: str | None = None
    line: int | None = None
    end_line: int | None = None
    column: int | None = None
    rule_id: str | None = None
    cwe: list[str] = Field(default_factory=list)
    cve: str | None = None
    package: str | None = None
    installed_version: str | None = None
    fixed_versions: list[str] = Field(default_factory=list)
    references: list[str] = Field(default_factory=list)
    snippet: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)
    explanation: str | None = None


class ScannerRun(BaseModel):
    scanner: ScannerName
    executed: bool
    ok: bool
    exit_code: int | None = None
    duration_s: float = 0.0
    error: str | None = None
    findings_count: int = 0
    command: list[str] = Field(default_factory=list)


class ScanSummary(BaseModel):
    total: int = 0
    by_severity: dict[Severity, int] = Field(default_factory=dict)
    by_scanner: dict[ScannerName, int] = Field(default_factory=dict)
    highest_severity: Severity | None = None
    failed: bool = False


class ScanResult(BaseModel):
    started_at: datetime
    finished_at: datetime
    duration_s: float
    findings: list[Finding] = Field(default_factory=list)
    runs: list[ScannerRun] = Field(default_factory=list)
    summary: ScanSummary = Field(default_factory=ScanSummary)


class SecurityReport(BaseModel):
    format: ReportFormat
    content: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


SecurityTask.model_rebuild()
