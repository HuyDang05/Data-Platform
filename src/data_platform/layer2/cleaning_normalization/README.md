# L2-M04 — Data Cleaning & Normalization

L2-M04 owns deterministic representation normalization for committed L2-M02 raw envelopes and
sealed L2-M03 document extractions. Its public v1 boundary is DRAFT until contract and checkpoint
evidence is reviewed.

The module preserves immutable raw/citation evidence, distinguishes all closed value states, binds
exact policy versions, emits body-free lineage/observations, and exposes only terminal sealed batch
pages. It never calls an LLM, guesses missing evidence, merges entities across sources, imports
upstream internals, or writes Layer 3.

Runtime registration is capability-gated and disabled by default. Local content storage is allowed
only for development/checkpoint profiles and is rejected for production composition. CP-L2-01 and
CP-L2-02 status must be derived from exact recorded evidence, never from this README or local
fixtures alone.
