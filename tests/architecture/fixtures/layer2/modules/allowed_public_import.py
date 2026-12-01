"""Synthetic cross-module public import."""

from data_platform.layer2_processing.m03_document_extraction.public import ExtractionResultV1

__architecture_module__ = (
    "data_platform.layer2_processing.m01_processing_workflow.application.synthetic"
)

__all__ = ["ExtractionResultV1"]
