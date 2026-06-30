"""Merge package: identity matching + conflict resolution + confidence/provenance."""

from eightfold.merge.engine import build_profiles, merge_cluster
from eightfold.merge.matching import cluster_records

__all__ = ["build_profiles", "merge_cluster", "cluster_records"]
