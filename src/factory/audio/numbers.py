"""AUD-06 — spoken numbers: normalise, compare, and fail on a mismatch.

The text fact-audit proves the *script* is grounded. It proves nothing about
the sound: a speech engine can read ``82,000`` as "eighty-two hundred", and the
channel's 0% hallucination claim is then false on screen. This module turns
both sides into values — the script line and the ASR transcript — and reports
three failures: a number that was spoken and not heard, a number that was heard
and not spoken, and a spoken number that does not sit in the scene's fact
ledger.

It handles the two forms a number takes in speech:

* **figures** — ``82,000``, ``$3.5``, ``12%``, ``-4.2``;
* **words** — ``eighty-two thousand``, ``three point five``, ``one point two
  billion``, ``minus four``.

Two rules keep the check honest. A number is a value, never a string, so
``82,000`` and ``eighty-two thousand`` compare equal. And a run of number words
is parsed as a whole (``twenty`` + ``five`` is 25, not 20 and 5), because ASR
emits the words separately.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

UNITS: dict[str, int] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
TENS: dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
SCALES: dict[str, float] = {
    "hundred": 100.0,
    "thousand": 1e3,
    "million": 1e6,
    "billion": 1e9,
    "trillion": 1e12,
}
NUMBER_WORDS = set(UNITS) | set(TENS) | set(SCALES)
SIGN_WORDS = {"minus", "negative"}
FILLER_WORDS = {"and"}
DECIMAL_WORD = "point"
PERCENT_WORDS = {"percent", "percentage"}

_LITERAL = re.compile(r"(?<![\w.])[-+]?\$?\d[\d,]*(?:\.\d+)?(?: ?%)?")


class NumberError(ValueError):
    """A number could not be read, or the check could not run."""


@dataclass(frozen=True)
class SpokenNumber:
    """One number as it appears in text, with the value it means."""

    raw: str
    value: float
    kind: str  # "figure" or "words"

    def to_json(self) -> dict[str, object]:
        return {"raw": self.raw, "value": self.value, "kind": self.kind}


def _clean_literal(raw: str) -> tuple[float, bool]:
    text = raw.strip().replace(",", "").replace("$", "").replace(" ", "")
    percent = text.endswith("%")
    if percent:
        text = text[:-1]
    return float(text), percent


def _is_number_word(word: str) -> bool:
    parts = [part for part in word.split("-") if part]
    return bool(parts) and all(part in NUMBER_WORDS for part in parts)


def parse_word_run(words: list[str]) -> float | None:
    """Parse a run of number words, or return None if the run is not a number."""
    tokens = [w.strip(".,;:!?()[]{}\"'\u2014\u2013-").lower() for w in words]
    tokens = [t for t in tokens if t]
    if not tokens:
        return None
    negative = False
    while tokens and tokens[0] in SIGN_WORDS:
        negative = True
        tokens.pop(0)
    if not tokens:
        return None
    # a leading "a" / "an" only counts in "a million"
    if tokens[0] in {"a", "an"} and len(tokens) > 1 and tokens[1] in SCALES:
        tokens = tokens[1:]
        tokens.insert(0, "one")

    if DECIMAL_WORD in tokens:
        split = tokens.index(DECIMAL_WORD)
        whole_part, fraction_part = tokens[:split], tokens[split + 1 :]
        if not fraction_part:
            return None
        whole = _parse_integer(whole_part) if whole_part else 0
        if whole is None:
            return None
        digits = ""
        for word in fraction_part:
            if word in SCALES:
                # "one point two billion" -> 1.2 * 1e9
                value = float(f"{int(whole)}.{digits}")
                return (-1 if negative else 1) * value * SCALES[word]
            if word in UNITS:
                digits += str(UNITS[word])
            elif word in TENS:
                digits += str(TENS[word])
            else:
                return None
        return (-1 if negative else 1) * float(f"{int(whole)}.{digits}")

    whole = _parse_integer(tokens)
    if whole is None:
        return None
    return (-1 if negative else 1) * whole


def _parse_integer(tokens: list[str]) -> float | None:
    total = 0.0
    current = 0.0
    found = False
    # "eighty-two" is two words said as one: split before reading.
    expanded = [piece for token in tokens for piece in token.split("-") if piece]
    for word in expanded:
        if word in FILLER_WORDS:
            continue
        if word in UNITS:
            current += UNITS[word]
            found = True
        elif word in TENS:
            current += TENS[word]
            found = True
        elif word == "hundred":
            current = max(1.0, current) * 100.0
            found = True
        elif word in SCALES:
            total += max(1.0, current) * SCALES[word]
            current = 0.0
            found = True
        else:
            return None
    if not found:
        return None
    return total + current


def parse_token(token: str) -> float | None:
    """Read one token: a figure, a percent, or a single number word."""
    stripped = token.strip()
    if not stripped:
        return None
    literal = _LITERAL.fullmatch(stripped)
    if literal:
        try:
            return _clean_literal(literal.group(0))[0]
        except ValueError:
            return None
    cleaned = re.sub(r"[^\w.%$-]", "", stripped)
    if not cleaned:
        return None
    return parse_word_run([cleaned])


def numbers_in(text: str) -> tuple[SpokenNumber, ...]:
    """Every number in a string, in reading order. Figures win over the words."""
    found: list[tuple[int, SpokenNumber]] = []
    covered: list[tuple[int, int]] = []

    for match in _LITERAL.finditer(text):
        try:
            value, _ = _clean_literal(match.group(0))
        except ValueError:
            continue
        end = match.end()
        # "1.2 billion" is one number, not 1.2 and a billion.
        suffix = re.match(r"\s*(thousand|million|billion|trillion)\b", text[end:], re.IGNORECASE)
        if suffix:
            value *= SCALES[suffix.group(1).lower()]
            end += suffix.end()
        else:
            percent = re.match(r"\s*(percent|percentage)\b", text[end:], re.IGNORECASE)
            if percent:
                end += percent.end()
        found.append(
            (match.start(), SpokenNumber(raw=text[match.start() : end], value=value, kind="figure"))
        )
        covered.append((match.start(), end))

    tokens = list(re.finditer(r"[A-Za-z]+(?:-[A-Za-z]+)*", text))
    index = 0
    while index < len(tokens):
        word = tokens[index].group(0).lower()
        if not _is_number_word(word) and word not in SIGN_WORDS:
            index += 1
            continue
        end = index
        run: list[str] = []
        while end < len(tokens):
            candidate = tokens[end].group(0).lower()
            if _is_number_word(candidate) or candidate in FILLER_WORDS or candidate in SIGN_WORDS:
                run.append(candidate)
                end += 1
                continue
            if candidate in DECIMAL_WORD:
                run.append(candidate)
                end += 1
                continue
            break
        if not run:
            index += 1
            continue
        start_char, end_char = tokens[index].start(), tokens[end - 1].end()
        if any(s < end_char and start_char < e for s, e in covered):
            index = end
            continue
        word_value = parse_word_run(run)
        if word_value is not None:
            found.append(
                (
                    start_char,
                    SpokenNumber(raw=text[start_char:end_char], value=word_value, kind="words"),
                )
            )
        index = end

    found.sort(key=lambda item: item[0])
    return tuple(number for _, number in found)


def _matches(left: float, right: float, tolerance: float) -> bool:
    if tolerance <= 0:
        return round(left, 6) == round(right, 6)
    if right == 0:
        return abs(left) <= tolerance
    return abs(left - right) / abs(right) <= tolerance


@dataclass(frozen=True)
class Finding:
    kind: str  # "missing", "extra", "ungrounded"
    value: float
    detail: str

    def to_json(self) -> dict[str, object]:
        return {"kind": self.kind, "value": self.value, "detail": self.detail}


@dataclass(frozen=True)
class NumberAudit:
    """The result of comparing script numbers, heard numbers and fact values."""

    ok: bool
    spoken: tuple[float, ...]
    heard: tuple[float, ...]
    findings: tuple[Finding, ...]

    def to_json(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "spoken": list(self.spoken),
            "heard": list(self.heard),
            "findings": [f.to_json() for f in self.findings],
        }


def audit_spoken_numbers(
    script_text: str,
    transcript: str,
    fact_values: tuple[float, ...] = (),
    tolerance: float = 0.05,
) -> NumberAudit:
    """Diff what should have been said, what was heard, and what the facts say.

    A number missing from the transcript is a speech failure. A number heard
    and not written is an invented number. A written number outside the fact
    tolerance is not grounded, whatever the engine said.
    """
    spoken_numbers = numbers_in(script_text)
    heard_numbers = numbers_in(transcript)
    spoken = tuple(n.value for n in spoken_numbers)
    heard = tuple(n.value for n in heard_numbers)
    findings: list[Finding] = []

    remaining = list(spoken)
    for number in heard_numbers:
        match = next((value for value in remaining if _matches(number.value, value, 0.0)), None)
        if match is None:
            findings.append(
                Finding("extra", number.value, f"heard {number.raw!r} but the script does not say it")
            )
            continue
        remaining.remove(match)

    for number in spoken_numbers:
        if any(_matches(value, number.value, 0.0) for value in heard):
            continue
        findings.append(
            Finding("missing", number.value, f"the script says {number.raw!r} but it was not heard")
        )

    if fact_values:
        for number in spoken_numbers:
            if not any(_matches(number.value, fact, tolerance) for fact in fact_values):
                findings.append(
                    Finding(
                        "ungrounded",
                        number.value,
                        f"{number.raw!r} is not within {tolerance:.0%} of any fact value",
                    )
                )

    return NumberAudit(ok=not findings, spoken=spoken, heard=heard, findings=tuple(findings))


def is_number_token(token: str) -> bool:
    """True when a token carries a number (used by the aligner to merge runs)."""
    cleaned = re.sub(r"[^\w.%$-]", "", token).lower()
    return bool(cleaned) and (_is_number_word(cleaned) or parse_token(token) is not None)


__all__ = [
    "Finding",
    "NUMBER_WORDS",
    "NumberAudit",
    "NumberError",
    "SpokenNumber",
    "audit_spoken_numbers",
    "is_number_token",
    "numbers_in",
    "parse_token",
    "parse_word_run",
]
