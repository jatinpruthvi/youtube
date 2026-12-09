"""AUD-02 — the pronunciation lexicon and the pause preprocessor.

MeloTTS reads plain text, so the lexicon cannot depend on SSML: it respells a
hard term in the plain string ("Liechtenstein" → "LIK-ten-styne") and it also
emits the same string as SSML with explicit ``<break>`` elements for an engine
that reads markup. Both forms come from one match, so they cannot drift apart.

Three rules make the substitution safe:

* **longest term first**, so ``PPP$`` wins over ``PPP``;
* **word boundaries** that treat ``-`` as a separator, so ``CHF`` inside
  ``CHF-denominated`` still matches but ``CHF`` inside ``CHFX`` does not;
* **case-sensitive matching.** ``Fed`` is the central bank and ``fed`` is a
  verb. A lexicon that rewrites the verb is worse than no lexicon.

A term marked ``blocked`` has no verified pronunciation. The preprocessor
reports it instead of guessing, and the narration router refuses the episode.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping
from xml.sax.saxutils import escape

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "config" / "audio" / "lexicon.json"
_BREAK_MARK = "\x00{}\x00"
_BREAK_PATTERN = re.compile(_BREAK_MARK.format(r"(\d+)"))


class LexiconError(ValueError):
    """The lexicon file is missing, malformed, or has a duplicate term."""


@dataclass(frozen=True)
class Entry:
    term: str
    spoken: str
    kind: str = "term"
    blocked: bool = False


@dataclass(frozen=True)
class Applied:
    """One substitution that actually happened, and how often."""

    term: str
    spoken: str
    count: int


@dataclass(frozen=True)
class Processed:
    """Both output forms of one narration string."""

    plain: str
    ssml: str
    applied: tuple[Applied, ...]
    breaks: int
    blocked: tuple[str, ...] = ()

    @property
    def changed(self) -> bool:
        return bool(self.applied)


def _boundary(term: str) -> str:
    # Letters and digits bound a term; a hyphen does not, so a compound such as
    # ``CHF-denominated`` still speaks its currency.
    return f"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])"


def _is_number_dot(text: str, index: int) -> bool:
    """A period inside ``3.5`` or ``U.S.`` is not the end of a sentence."""
    previous = text[index - 1] if index else ""
    following = text[index + 1] if index + 1 < len(text) else ""
    return (previous.isdigit() and following.isdigit()) or (previous.isupper() and following.isupper())


class Lexicon:
    """An immutable, versioned term list."""

    def __init__(
        self,
        version: str,
        entries: Iterable[Entry],
        pauses_ms: Mapping[str, int] | None = None,
    ) -> None:
        if not version.strip():
            raise LexiconError("the lexicon needs a version: AudioSpec records it")
        items = list(entries)
        by_term: dict[str, Entry] = {}
        for entry in items:
            if not entry.term.strip():
                raise LexiconError("a lexicon entry has an empty term")
            if not entry.spoken.strip():
                raise LexiconError(f"entry {entry.term!r} has no spoken form")
            if entry.term in by_term:
                raise LexiconError(f"duplicate term {entry.term!r} in the lexicon")
            by_term[entry.term] = entry
        self._version = version
        self._entries = by_term
        self._pauses: dict[str, int] = {k: int(v) for k, v in (pauses_ms or {}).items()}
        ordered = sorted(by_term.values(), key=lambda e: len(e.term), reverse=True)
        self._pattern = re.compile("|".join(_boundary(e.term) for e in ordered)) if ordered else None

    # ---- reading -------------------------------------------------------
    @property
    def version(self) -> str:
        return self._version

    def __len__(self) -> int:
        return len(self._entries)

    def terms(self) -> tuple[str, ...]:
        return tuple(sorted(self._entries))

    def lookup(self, term: str) -> Entry | None:
        return self._entries.get(term)

    @classmethod
    def load(cls, path: Path | str | None = None) -> "Lexicon":
        source = Path(path) if path else DEFAULT_PATH
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except OSError as exc:
            raise LexiconError(f"cannot read the lexicon at {source}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise LexiconError(f"the lexicon at {source} is not valid JSON: {exc}") from exc

        raw_entries = payload.get("entries")
        if not isinstance(raw_entries, list) or not raw_entries:
            raise LexiconError(f"the lexicon at {source} has no entries")
        entries: list[Entry] = []
        for index, raw in enumerate(raw_entries):
            try:
                entries.append(
                    Entry(
                        term=str(raw["term"]),
                        spoken=str(raw["spoken"]),
                        kind=str(raw.get("kind", "term")),
                        blocked=bool(raw.get("blocked", False)),
                    )
                )
            except (KeyError, TypeError, AttributeError) as exc:
                raise LexiconError(f"entry {index} at {source} is malformed: {exc}") from exc
        pauses = payload.get("pauses_ms", {})
        if not isinstance(pauses, dict):
            raise LexiconError(f"pauses_ms at {source} must be an object")
        return cls(version=str(payload.get("version", "")), entries=entries, pauses_ms=pauses)

    # ---- substitution --------------------------------------------------
    def _apply(self, text: str, use_ssml: bool) -> tuple[str, list[Applied]]:
        if self._pattern is None:
            return (escape(text) if use_ssml else text), []

        counts: dict[str, int] = {}

        def replace(match: re.Match[str]) -> str:
            entry = self._entries[match.group(0)]
            counts[entry.term] = counts.get(entry.term, 0) + 1
            return entry.spoken

        substituted = self._pattern.sub(replace, text)
        applied = [Applied(term=t, spoken=self._entries[t].spoken, count=c) for t, c in sorted(counts.items())]
        return substituted, applied

    def _with_breaks(self, text: str) -> tuple[str, int]:
        """Insert a break marker after each pause character, skipping numbers."""
        out: list[str] = []
        placed = 0
        for index, char in enumerate(text):
            out.append(char)
            pause = self._pauses.get(char)
            if pause is None:
                continue
            if char == "." and _is_number_dot(text, index):
                continue
            out.append(_BREAK_MARK.format(pause))
            placed += 1
        return "".join(out), placed

    def to_markup(self, text: str) -> tuple[str, int]:
        """The same text as XML-safe SSML with ``<break>`` elements."""
        marked, placed = self._with_breaks(text)
        escaped = escape(marked)
        return _BREAK_PATTERN.sub(lambda m: f'<break time="{m.group(1)}ms"/>', escaped), placed


class PronunciationPreprocessor:
    """Turn narration into the text a speech engine should read."""

    def __init__(self, lexicon: Lexicon | None = None) -> None:
        self._lexicon = lexicon if lexicon is not None else Lexicon.load()

    @property
    def lexicon(self) -> Lexicon:
        return self._lexicon

    def process(self, text: str) -> Processed:
        if not text.strip():
            return Processed(plain=text, ssml=escape(text), applied=(), breaks=0, blocked=())
        plain, applied = self._lexicon._apply(text, use_ssml=False)
        ssml, breaks = self._lexicon.to_markup(plain)
        blocked = tuple(
            sorted({a.term for a in applied if (entry := self._lexicon.lookup(a.term)) and entry.blocked})
        )
        return Processed(plain=plain, ssml=ssml, applied=tuple(applied), breaks=breaks, blocked=blocked)
