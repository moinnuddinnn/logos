"""Verified mathematical dataset generation and audit."""

from logos.datasets.generator import DatasetError, generate
from logos.datasets.storage import audit_dataset, write_dataset

__all__ = ["DatasetError", "audit_dataset", "generate", "write_dataset"]
