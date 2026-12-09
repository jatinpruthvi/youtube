"""Script generation layer (SCR-02, SCR-03).

Converts a DataBrief into a causal documentary script + SceneGraph, using a
versioned prompt registry with prompt caching and provider fallback.
"""

from .generator import LLMClient, ScriptGenerator, ScriptResult

__all__ = ["ScriptGenerator", "ScriptResult", "LLMClient"]
