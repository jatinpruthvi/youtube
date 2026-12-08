"""The eleven boundary contracts (`SYSTEM_DESIGN.md` §4, frozen v1.0).

One model per boundary, each frozen, closed to unknown fields and versioned. The
registry below is what ``INF-06``'s fixture check walks: every contract must have
a valid fixture that parses and an invalid fixture that is refused.
"""

from __future__ import annotations

from typing import Type

from .audio import AudioSpec
from .base import (
    SUPPORTED_SCHEMA_VERSION,
    Contract,
    ContractVersionMismatch,
    content_hash,
    sha256_hex,
)
from .cost import CostEvent
from .facts import DataBrief, FactRecord, Statistic
from .publish import PublishReceipt
from .qa import ApprovalRecord, QCReport
from .render import RenderSpec
from .script import SceneGraph
from .stage import StageResult
from .topic import TopicBrief

CONTRACTS: dict[str, Type[Contract]] = {
    "TopicBrief": TopicBrief,
    "FactRecord": FactRecord,
    "DataBrief": DataBrief,
    "SceneGraph": SceneGraph,
    "AudioSpec": AudioSpec,
    "RenderSpec": RenderSpec,
    "QCReport": QCReport,
    "ApprovalRecord": ApprovalRecord,
    "PublishReceipt": PublishReceipt,
    "CostEvent": CostEvent,
    "StageResult": StageResult,
}

__all__ = [
    "CONTRACTS",
    "SUPPORTED_SCHEMA_VERSION",
    "ApprovalRecord",
    "AudioSpec",
    "Contract",
    "ContractVersionMismatch",
    "CostEvent",
    "DataBrief",
    "FactRecord",
    "PublishReceipt",
    "QCReport",
    "RenderSpec",
    "SceneGraph",
    "StageResult",
    "Statistic",
    "TopicBrief",
    "content_hash",
    "sha256_hex",
]
