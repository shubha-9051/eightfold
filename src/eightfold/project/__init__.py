"""Projection package: config-driven projection of the canonical record.

``MissingValueError`` is re-exported here for convenience (it actually lives in
``eightfold.validate``).
"""

from eightfold.project.projection import (
    FieldSpec,
    ProjectionConfig,
    load_config,
    project,
    resolve_path,
)
from eightfold.validate import MissingValueError

__all__ = [
    "FieldSpec",
    "ProjectionConfig",
    "load_config",
    "project",
    "resolve_path",
    "MissingValueError",
]
