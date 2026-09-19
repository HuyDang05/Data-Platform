"""First-party Markdown/TXT walker for ATX headings, lists, fences, and paragraphs."""

from __future__ import annotations

import re
from collections.abc import Sequence
from hashlib import sha256

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.ports.document_parser import ParsedBlock
from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode

MARKDOWN_PARSER_PROFILE = "parser.markdown-txt.v1"
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


class MarkdownParser:
    profile_id = MARKDOWN_PARSER_PROFILE
    media_types = frozenset({"text/markdown", "text/plain"})

    def parse(self, content: DocumentContent) -> Sequence[ParsedBlock]:
        try:
            text = content.payload.decode("utf-8")
        except UnicodeDecodeError as error:
            raise DocumentationContextError(
                Layer1V4ErrorCode.PARSE_FAILED,
                "Markdown document is not valid UTF-8",
            ) from error
        lines = text.splitlines()
        heading_stack: list[tuple[int, str]] = []
        blocks: list[ParsedBlock] = []
        buffer: list[str] = []
        in_fence = False
        current_kind = "paragraph"

        def flush() -> None:
            nonlocal buffer, current_kind
            joined = "\n".join(buffer).strip()
            buffer = []
            if not joined:
                return
            path = tuple(title for _, title in heading_stack)
            blocks.append(
                ParsedBlock(
                    ordinal=len(blocks),
                    kind=current_kind,
                    heading_path=path,
                    location={
                        "location_kind": "HEADING_BLOCK",
                        "heading_path": list(path),
                        "block_ordinal": len(blocks),
                    },
                    text=joined,
                    text_checksum=sha256(joined.encode()).hexdigest(),
                )
            )
            current_kind = "paragraph"

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("```"):
                if in_fence:
                    buffer.append(line)
                    flush()
                    in_fence = False
                else:
                    flush()
                    in_fence = True
                    current_kind = "code"
                    buffer.append(line)
                continue
            if in_fence:
                buffer.append(line)
                continue
            heading = _HEADING.match(stripped)
            if heading is not None:
                flush()
                level = len(heading.group(1))
                title = heading.group(2).strip()
                heading_stack = [item for item in heading_stack if item[0] < level]
                heading_stack.append((level, title))
                path = tuple(item[1] for item in heading_stack)
                blocks.append(
                    ParsedBlock(
                        ordinal=len(blocks),
                        kind="heading",
                        heading_path=path,
                        location={
                            "location_kind": "HEADING_BLOCK",
                            "heading_path": list(path),
                            "block_ordinal": len(blocks),
                        },
                        text=title,
                        text_checksum=sha256(title.encode()).hexdigest(),
                    )
                )
                continue
            if stripped.startswith(("-", "*", "+")) or re.match(r"^\d+\.\s+", stripped):
                if current_kind != "list":
                    flush()
                    current_kind = "list"
                buffer.append(stripped)
                continue
            if not stripped:
                flush()
                continue
            if current_kind != "paragraph":
                flush()
                current_kind = "paragraph"
            buffer.append(stripped)
        flush()
        if not blocks:
            raise DocumentationContextError(
                Layer1V4ErrorCode.NO_EXTRACTABLE_TEXT,
                "Markdown document has no extractable text",
            )
        return tuple(blocks)
