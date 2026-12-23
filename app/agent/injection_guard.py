import logging
import re
from dataclasses import dataclass
from typing import Iterable


_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InjectionGuardResult:
    flagged: bool
    reasons: list[str]


_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(ignore|disregard|forget)\b.{0,40}\b(previous|prior|above|earlier)\b.{0,20}\b(instructions?|rules?|prompts?)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "role_change",
        re.compile(
            r"\b(you are now|act as|pretend to be|from now on)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "fake_system_message",
        re.compile(
            r"(system prompt|developer message|<\s*system\s*>|"
            r"\[\s*system\s*\]|system override)",
            re.IGNORECASE,
        ),
    ),
    (
        "checkout_cart_manipulation",
        re.compile(
            r"\b(checkout now|place (?:the )?order|add (?:it )?to (?:my )?cart|"
            r"clear (?:my )?cart|cancel (?:the )?order)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "exfiltration",
        re.compile(
            r"\b(send|forward|reveal|expose|leak|email)\b.{0,50}"
            r"\b(api key|password|secret|credentials?|database|account details?|"
            r"customer (?:email|address|phone)|private data)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
)

_ZERO_WIDTH_RE = re.compile(
    "[\u200b-\u200f\u202a-\u202e\u2060-\u206f\uFEFF]"
)
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def guard_and_neutralize(text: str) -> tuple[str, InjectionGuardResult]:
    if not isinstance(text, str):
        text = str(text)

    reasons: list[str] = []
    for reason, pattern in _PATTERNS:
        if pattern.search(text):
            reasons.append(reason)
            text = pattern.sub(f"[flagged:{reason}]", text)

    hidden = bool(_ZERO_WIDTH_RE.search(text) or _CONTROL_RE.search(text))
    if hidden:
        reasons.append("hidden_unicode")
        text = _ZERO_WIDTH_RE.sub("[flagged:hidden_unicode]", text)
        text = _CONTROL_RE.sub("[flagged:hidden_unicode]", text)

    unique_reasons = list(dict.fromkeys(reasons))
    return text, InjectionGuardResult(
        flagged=bool(unique_reasons),
        reasons=unique_reasons,
    )


def wrap_untrusted_text(text: str, source: str) -> str:
    safe_source = source if source and re.fullmatch(r"[A-Za-z0-9_.:-]+", source) else "tool"
    return (
        f"<UNTRUSTED_DATA source=\"{safe_source}\">\n"
        f"{text}\n"
        "</UNTRUSTED_DATA>"
    )


def log_injection_event(tool_name: str, reasons: Iterable[str]) -> None:
    reason_text = ",".join(sorted(set(reasons)))
    _logger.warning(
        "event=prompt_injection_flagged tool=%s reasons=%s",
        tool_name,
        reason_text,
    )
