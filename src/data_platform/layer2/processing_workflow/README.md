# L2-M01 Processing Workflow Orchestrator

The module owns canonical manifest intake, durable inbox/deduplication, immutable workflow
snapshots, processing/step state machines, control/replay decisions and recovery coordination.
Its public v1 contracts contain identities, immutable references and safe metadata only.

M01 does not read MongoDB documents or Drive bytes and implements no M02–M08 business algorithm.
There is no M01 HTTP/UI endpoint in this increment. Module-local composition and worker descriptors
remain inert unless both the runtime capability and CP-L2-01 approval inputs are explicit. The
global bootstrap does not import or mount Layer 2.
