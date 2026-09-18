"""Strict OpenAPI document parsing without following remote references."""

from __future__ import annotations

import json
from typing import Any

import yaml

from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode


class _UniqueLoader(yaml.SafeLoader):
    pass


def _construct_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    mapping: dict[object, object] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                None, None, "duplicate mapping key", key_node.start_mark
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate object keys")
    return dict(pairs)


def parse_openapi_document(content: bytes) -> dict[str, Any]:
    if not content.strip():
        raise CapabilityContractError(
            Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID,
            "OpenAPI document is empty",
        )
    text = content.decode("utf-8")
    try:
        if text.lstrip().startswith("{"):
            document = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        else:
            document = yaml.load(text, Loader=_UniqueLoader)  # noqa: S506
    except (json.JSONDecodeError, yaml.YAMLError, ValueError, UnicodeDecodeError) as error:
        raise CapabilityContractError(
            Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID,
            "OpenAPI document is malformed",
        ) from error
    if not isinstance(document, dict):
        raise CapabilityContractError(
            Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID,
            "OpenAPI document must be an object",
        )
    version = str(document.get("openapi", ""))
    if not version.startswith("3.1"):
        raise CapabilityContractError(
            Layer1V3ErrorCode.CONTRACT_VERSION_UNSUPPORTED,
            "OpenAPI profile must be 3.1.1",
        )
    if "paths" not in document or not isinstance(document.get("info"), dict):
        raise CapabilityContractError(
            Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID,
            "OpenAPI document is missing required sections",
        )
    return document
