# L2-M05 Entity Resolution & Record Linkage

M05 owns deterministic candidate generation, feature/conflict scoring, link decisions, canonical
entity snapshots, typed relations, explicit merge/split transitions and their provenance. It consumes
only immutable M04 public references and emits complete, checksum-bound batches for M06/M08 readers.

The current runtime is local and deliberately not mounted globally. Auto-link remains disabled until
segment-specific held-out gold gates pass. Review consumption remains disabled until M08 publishes an
exact-version contract. Optional assist is untrusted, disabled by default and cannot satisfy evidence
or decision gates. No document body, normalized PII, secret, host path or prompt text enters logs,
status, audit or safe-metadata tables. M05 never assigns business meaning and has no LLM decision path.
