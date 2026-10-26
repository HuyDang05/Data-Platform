"""Synthetic cross-module internal import violation."""

from data_platform.layer2.document_extraction.domain import document

__architecture_module__ = "data_platform.layer2.processing_workflow.application.synthetic"

__all__ = ["document"]
