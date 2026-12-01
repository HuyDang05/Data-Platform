"""Public identity of the bounded input handed to the run-level M08 node.

A run has far more outputs than one step command may carry, so M01 hands M08
a single ``RUN_OUTPUT_SET`` reference whose checksum is the exact digest of
every predecessor output.  Consumers re-derive it with :func:`run_output_set`.
"""

from data_platform.layer2_processing.m01_processing_workflow.domain.snapshots import (
    QUALITY_NODE_KEY,
    RUN_OUTPUT_SET_KIND,
    quality_predecessors,
    run_output_set,
)

__all__ = [
    "QUALITY_NODE_KEY",
    "RUN_OUTPUT_SET_KIND",
    "quality_predecessors",
    "run_output_set",
]
