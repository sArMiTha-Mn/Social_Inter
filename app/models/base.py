"""Shared base entity behavior for IntraSocial OOP domain classes."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass
class BaseEntity:
    """Base OOP entity providing dictionary serialization."""

    id: int
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert domain object to a plain dictionary."""
        return asdict(self)
