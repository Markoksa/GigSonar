"""Source interface. Every source fetches recent posts and returns RawPost objects."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import RawPost


class Source(ABC):
    name: str = "base"
    default_enabled: bool = True

    @abstractmethod
    async def fetch(self) -> list[RawPost]:
        """Fetch recent posts. Must be safe to call every sweep."""
