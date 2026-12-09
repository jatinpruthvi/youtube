"""A recorded model response, replayed as an ``LLMClient``.

The script generator needs a model. For local runs and CI there is no key and no
network, so this client returns one recorded response from disk. It is the same
seam the generator tests use: the generator cannot tell the difference, so the
whole chain from DataBrief to SceneGraph runs offline.

Record a new response by saving the model's JSON answer (``word_count`` plus
``scene_graph``) to a file and passing it with ``--script``.
"""

from __future__ import annotations

from pathlib import Path


class RecordedLLM:
    """Replays one recorded response for every call."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._text = self.path.read_text(encoding="utf-8")

    def generate(
        self,
        model_id: str,
        system_prompt: str,
        user_prompt: str,
        cached_prefix: str | None = None,
    ) -> str:
        """Return the recorded text; the prompts are ignored on purpose."""
        return self._text
