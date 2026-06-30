

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FieldValue:
   

    value: Any
    source: str  
    method: str  
    confidence: float  


@dataclass
class SourceRecord:
    

    source: str
    fields: dict[str, list[FieldValue]] = field(default_factory=dict)

    def add(self, name: str, value: Any, method: str, confidence: float) -> None:
        """Record a candidate value for ``name`` unless it's empty."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return
        self.fields.setdefault(name, []).append(
            FieldValue(value=value, source=self.source, method=method, confidence=confidence)
        )

    def get(self, name: str) -> list[FieldValue]:
        return self.fields.get(name, [])
