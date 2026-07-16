"""Default secret-detection regex patterns."""
from __future__ import annotations

from agents.security.models import SecretPattern, Severity


def default_secret_patterns() -> list[SecretPattern]:
    return [
        SecretPattern(name="AWS Access Key ID",
                      regex=r"\b(AKIA|ASIA)[0-9A-Z]{16}\b",
                      severity=Severity.CRITICAL),
        SecretPattern(name="AWS Secret Access Key",
                      regex=r"(?i)aws(.{0,20})?(secret|sk)[^\n]{0,3}[:=]\s*['\"]?"
                            r"[A-Za-z0-9/+=]{40}['\"]?",
                      severity=Severity.CRITICAL),
        SecretPattern(name="GitHub Token",
                      regex=r"\bgh[pousr]_[A-Za-z0-9]{36,255}\b",
                      severity=Severity.CRITICAL),
        SecretPattern(name="GitLab PAT",
                      regex=r"\bglpat-[A-Za-z0-9_\-]{20,}\b",
                      severity=Severity.CRITICAL),
        SecretPattern(name="Slack Token",
                      regex=r"\bxox[abpors]-[A-Za-z0-9-]{10,}\b",
                      severity=Severity.HIGH),
        SecretPattern(name="Stripe Secret Key",
                      regex=r"\bsk_(live|test)_[A-Za-z0-9]{16,}\b",
                      severity=Severity.CRITICAL),
        SecretPattern(name="Stripe Restricted Key",
                      regex=r"\brk_(live|test)_[A-Za-z0-9]{16,}\b",
                      severity=Severity.HIGH),
        SecretPattern(name="Google API Key",
                      regex=r"\bAIza[0-9A-Za-z_\-]{35}\b",
                      severity=Severity.HIGH),
        SecretPattern(name="OpenAI API Key",
                      regex=r"\bsk-[A-Za-z0-9]{20,}T3BlbkFJ[A-Za-z0-9]{20,}\b",
                      severity=Severity.CRITICAL),
        SecretPattern(name="Anthropic API Key",
                      regex=r"\bsk-ant-[A-Za-z0-9_\-]{80,}\b",
                      severity=Severity.CRITICAL),
        SecretPattern(name="JWT",
                      regex=r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"
                            r"\.[A-Za-z0-9_\-]{10,}\b",
                      severity=Severity.MEDIUM),
        SecretPattern(name="Private Key Block",
                      regex=r"-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----",
                      severity=Severity.CRITICAL),
        SecretPattern(name="Generic API Key Assignment",
                      regex=r"(?i)(api[_-]?key|secret|token|passwd|password)"
                            r"\s*[:=]\s*['\"][A-Za-z0-9_\-]{20,}['\"]",
                      severity=Severity.MEDIUM),
    ]
