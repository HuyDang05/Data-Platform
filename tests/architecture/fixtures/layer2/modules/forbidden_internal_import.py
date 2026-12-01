"""Synthetic cross-module internal import violation."""

from data_platform.layer2_processing.m03_document_extraction.domain import document

__architecture_module__ = (
    "data_platform.layer2_processing.m01_processing_workflow.application.synthetic"
)

__all__ = ["document"]
