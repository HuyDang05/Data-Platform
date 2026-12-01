"""Isolated bounded parser process with watchdog termination."""

from __future__ import annotations

import multiprocessing
import queue
from typing import Any

from data_platform.layer2_processing.m03_document_extraction.domain import (
    ParserUnitInput,
    ParserUnitResult,
)
from data_platform.layer2_processing.m03_document_extraction.ports import DocumentParser


def _child(queue_out: Any, parser: DocumentParser, unit: ParserUnitInput) -> None:
    import socket

    def denied(*_args: object, **_kwargs: object) -> None:
        raise PermissionError("network is disabled in M03 parser workers")

    socket.socket = denied  # type: ignore[assignment,misc]
    try:
        queue_out.put(("ok", parser.parse_unit(unit)))
    except Exception as error:
        queue_out.put(("error", type(error).__name__, str(error)[:256]))


class IsolatedParserRunner:
    def run(self, parser: DocumentParser, unit: ParserUnitInput) -> ParserUnitResult:
        context = multiprocessing.get_context("spawn")
        output = context.Queue(maxsize=1)
        process = context.Process(target=_child, args=(output, parser, unit), daemon=True)
        process.start()
        try:
            # Read before join: a large ParserUnitResult can fill the pipe while
            # the queue feeder is flushing. Joining first deadlocks the child and
            # turns successful PDF extraction into a false parser timeout.
            frame = output.get(timeout=unit.timeout_seconds)
        except queue.Empty as error:
            if process.is_alive():
                process.terminate()
                process.join(5)
                raise ValueError("L2-M03-PARSER-TIMEOUT") from error
            raise ValueError("L2-M03-CORRUPT-FILE") from error
        process.join(5)
        if process.is_alive():
            process.terminate()
            process.join(5)
        if frame[0] != "ok":
            reason = frame[2]
            if isinstance(reason, str) and reason.startswith("L2-M03-"):
                raise ValueError(reason)
            raise ValueError("L2-M03-CORRUPT-FILE")
        result = frame[1]
        if not isinstance(result, ParserUnitResult):
            raise ValueError("L2-M03-CORRUPT-FILE")
        return result


__all__ = ["IsolatedParserRunner"]
