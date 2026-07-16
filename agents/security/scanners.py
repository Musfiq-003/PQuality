"""Scanner adapters: Bandit, Semgrep, pip-audit, secret scanner."""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from agents.security._process import run_cmd, which
from agents.security.models import (
    Finding,
    ScannerName,
    ScannerRun,
    SecretPattern,
    SecurityTask,
    Severity,
)
from agents.security.patterns import default_secret_patterns


class Scanner(Protocol):
    name: ScannerName
    async def scan(self, task: SecurityTask) -> tuple[list[Finding], ScannerRun]: ...


# --------------------------------------------------------------------------- #
# Bandit
# --------------------------------------------------------------------------- #

_BANDIT_SEV = {
    "UNDEFINED": Severity.INFO, "LOW": Severity.LOW,
    "MEDIUM": Severity.MEDIUM, "HIGH": Severity.HIGH,
}


class BanditScanner:
    name = ScannerName.BANDIT

    async def scan(self, task):
        started = datetime.utcnow()
        cmd = [
            sys.executable, "-m", "bandit", "-r", *task.paths,
            "-f", "json", "-q",
            "-l", "-i",
            "--severity-level", task.bandit_severity.lower(),
            "--confidence-level", task.bandit_confidence.lower(),
        ]
        cwd = task.cwd or os.getcwd()
        env = {**os.environ, **task.env}
        try:
            out, err, code = await run_cmd(cmd, cwd, env, task.timeout_s)
        except Exception as exc:
            return [], _err_run(self.name, cmd, started, str(exc))

        findings: list[Finding] = []
        try:
            data = json.loads(out or "{}")
        except json.JSONDecodeError:
            return [], _err_run(self.name, cmd, started,
                                f"invalid JSON: {err.strip()[:200]}")

        for i, r in enumerate(data.get("results", []) or []):
            sev = _BANDIT_SEV.get(str(r.get("issue_severity", "")).upper(),
                                  Severity.LOW)
            findings.append(Finding(
                id=f"bandit:{r.get('test_id')}:{r.get('filename')}:{r.get('line_number')}:{i}",
                scanner=self.name,
                severity=sev,
                title=r.get("test_name") or r.get("test_id") or "Bandit finding",
                message=r.get("issue_text", ""),
                path=r.get("filename"),
                line=r.get("line_number"),
                rule_id=r.get("test_id"),
                cwe=[str((r.get("issue_cwe") or {}).get("id"))]
                    if (r.get("issue_cwe") or {}).get("id") else [],
                references=[u for u in [r.get("more_info")] if u],
                snippet=r.get("code"),
                raw=r,
            ))
        return findings, ScannerRun(
            scanner=self.name, executed=True, ok=True, exit_code=code,
            duration_s=_dur(started), findings_count=len(findings), command=cmd,
        )


# --------------------------------------------------------------------------- #
# Semgrep
# --------------------------------------------------------------------------- #

_SEMGREP_SEV = {
    "INFO": Severity.INFO, "WARNING": Severity.MEDIUM, "ERROR": Severity.HIGH,
}


class SemgrepScanner:
    name = ScannerName.SEMGREP

    async def scan(self, task):
        started = datetime.utcnow()
        exe = which("semgrep")
        cmd = ([exe] if exe else [sys.executable, "-m", "semgrep"]) + [
            "scan", "--config", task.semgrep_config, "--json", "--quiet",
            "--error", "--timeout", str(int(task.timeout_s)),
            *task.paths,
        ]
        cwd = task.cwd or os.getcwd()
        env = {**os.environ, **task.env, "SEMGREP_SEND_METRICS": "off"}
        try:
            out, err, code = await run_cmd(cmd, cwd, env, task.timeout_s)
        except Exception as exc:
            return [], _err_run(self.name, cmd, started, str(exc))

        findings: list[Finding] = []
        try:
            data = json.loads(out or "{}")
        except json.JSONDecodeError:
            return [], _err_run(self.name, cmd, started,
                                f"invalid JSON: {err.strip()[:200]}")

        for i, r in enumerate(data.get("results", []) or []):
            extra = r.get("extra", {}) or {}
            meta = extra.get("metadata", {}) or {}
            sev = _SEMGREP_SEV.get(str(extra.get("severity", "")).upper(),
                                   Severity.MEDIUM)
            start = r.get("start", {}) or {}
            end = r.get("end", {}) or {}
            findings.append(Finding(
                id=f"semgrep:{r.get('check_id')}:{r.get('path')}:{start.get('line')}:{i}",
                scanner=self.name,
                severity=sev,
                title=str(r.get("check_id", "semgrep")).split(".")[-1],
                message=extra.get("message", ""),
                path=r.get("path"),
                line=start.get("line"),
                end_line=end.get("line"),
                column=start.get("col"),
                rule_id=r.get("check_id"),
                cwe=_as_list(meta.get("cwe")),
                references=_as_list(meta.get("references")),
                snippet=extra.get("lines"),
                raw=r,
            ))
        return findings, ScannerRun(
            scanner=self.name, executed=True, ok=True, exit_code=code,
            duration_s=_dur(started), findings_count=len(findings), command=cmd,
        )


# --------------------------------------------------------------------------- #
# pip-audit
# --------------------------------------------------------------------------- #

class PipAuditScanner:
    name = ScannerName.PIP_AUDIT

    async def scan(self, task):
        started = datetime.utcnow()
        cmd = [sys.executable, "-m", "pip_audit", "--format", "json",
               "--progress-spinner", "off"]
        cwd = task.cwd or os.getcwd()
        for req in task.requirements:
            cmd += ["-r", req]
        if not task.requirements:
            # auto-discover
            for req in ("requirements.txt", "requirements-dev.txt"):
                if (Path(cwd) / req).exists():
                    cmd += ["-r", req]
            if task.include_pyproject and (Path(cwd) / "pyproject.toml").exists():
                # newer pip-audit accepts pyproject.toml via -r; fall back to
                # scanning the current environment when it doesn't.
                cmd += ["-r", "pyproject.toml"]

        env = {**os.environ, **task.env}
        try:
            out, err, code = await run_cmd(cmd, cwd, env, task.timeout_s)
        except Exception as exc:
            return [], _err_run(self.name, cmd, started, str(exc))

        findings: list[Finding] = []
        try:
            data = json.loads(out or "{}")
        except json.JSONDecodeError:
            return [], _err_run(self.name, cmd, started,
                                f"invalid JSON: {err.strip()[:200]}")

        deps = data.get("dependencies") if isinstance(data, dict) else data
        for i, dep in enumerate(deps or []):
            pkg = dep.get("name") or dep.get("package")
            version = dep.get("version")
            for j, vuln in enumerate(dep.get("vulns") or []):
                sev = _severity_from_cvss(vuln.get("cvss"))
                findings.append(Finding(
                    id=f"pip-audit:{pkg}:{version}:{vuln.get('id')}:{i}:{j}",
                    scanner=self.name,
                    severity=sev,
                    title=f"{pkg} {version}: {vuln.get('id')}",
                    message=vuln.get("description", ""),
                    package=pkg,
                    installed_version=version,
                    fixed_versions=list(vuln.get("fix_versions") or []),
                    cve=vuln.get("id") if str(vuln.get("id", "")).startswith("CVE") else None,
                    rule_id=vuln.get("id"),
                    references=_as_list(vuln.get("aliases")),
                    raw=vuln,
                ))
        return findings, ScannerRun(
            scanner=self.name, executed=True, ok=True, exit_code=code,
            duration_s=_dur(started), findings_count=len(findings), command=cmd,
        )


# --------------------------------------------------------------------------- #
# Secret Scanner (regex-based, no external deps)
# --------------------------------------------------------------------------- #

class SecretScanner:
    name = ScannerName.SECRETS

    def __init__(self, extra_patterns: list[SecretPattern] | None = None) -> None:
        self._extra = list(extra_patterns or [])

    async def scan(self, task):
        started = datetime.utcnow()
        patterns = default_secret_patterns() + self._extra + list(task.secret_patterns)
        compiled = [(p, re.compile(p.regex)) for p in patterns]
        excludes = set(task.secret_exclude_dirs)
        extensions = {e.lower() for e in task.secret_extensions}

        cwd = Path(task.cwd or os.getcwd())
        roots = [cwd / p for p in (task.paths or ["."])]
        findings: list[Finding] = []

        for root in roots:
            if not root.exists():
                continue
            iterable = root.rglob("*") if root.is_dir() else [root]
            for f in iterable:
                if not f.is_file():
                    continue
                if any(part in excludes for part in f.parts):
                    continue
                if extensions and f.suffix.lower() not in extensions \
                        and f.name.lower() not in extensions:
                    continue
                try:
                    if f.stat().st_size > 2_000_000:
                        continue
                    text = f.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for lineno, line in enumerate(text.splitlines(), start=1):
                    if len(line) > 4000:
                        continue
                    for pat, rx in compiled:
                        m = rx.search(line)
                        if not m:
                            continue
                        rel = str(f.relative_to(cwd)) if f.is_relative_to(cwd) else str(f)
                        findings.append(Finding(
                            id=f"secret:{pat.name}:{rel}:{lineno}",
                            scanner=self.name,
                            severity=pat.severity,
                            title=f"Possible {pat.name}",
                            message=f"Potential {pat.name} detected. "
                                    "Rotate the credential and remove it from source.",
                            path=rel,
                            line=lineno,
                            rule_id=pat.name,
                            snippet=_redact(line, m.group(0)),
                        ))
        return findings, ScannerRun(
            scanner=self.name, executed=True, ok=True, exit_code=0,
            duration_s=_dur(started), findings_count=len(findings),
            command=["secret-scanner", *(str(r) for r in roots)],
        )


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _dur(started: datetime) -> float:
    return (datetime.utcnow() - started).total_seconds()


def _err_run(name: ScannerName, cmd: list[str], started: datetime,
             error: str) -> ScannerRun:
    return ScannerRun(
        scanner=name, executed=True, ok=False, exit_code=None,
        duration_s=_dur(started), error=error, findings_count=0, command=cmd,
    )


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    return [str(value)]


def _severity_from_cvss(score: Any) -> Severity:
    try:
        s = float(score) if score is not None else 0.0
    except (TypeError, ValueError):
        s = 0.0
    if s >= 9.0:
        return Severity.CRITICAL
    if s >= 7.0:
        return Severity.HIGH
    if s >= 4.0:
        return Severity.MEDIUM
    if s > 0.0:
        return Severity.LOW
    return Severity.MEDIUM  # unknown CVSS but still a reported vuln


def _redact(line: str, secret: str) -> str:
    if len(secret) <= 8:
        redacted = "***"
    else:
        redacted = secret[:4] + "…" + secret[-2:]
    return line.replace(secret, redacted)[:400]
