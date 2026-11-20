# L3-CP03 evidence index

This is a sanitized local candidate evidence pack, not a PASS certificate. Base revision is
`4ffec4c404de9233f8d88182b7d67c831ba16174`; the implementation remains uncommitted.

- Fixture: synthetic `org-demo` Customer 360 for “Quang Huy”; no production payload or secret.
- Manifest inventory: `manifest-1`/v1/PARTIAL and `manifest-2`/v2/COMPLETE, deterministic SHA-256-like
  test checksums only.
- Scenarios: 3 entity objects, 120 PDF elements, 1 accepted fact, rejected-fact schema denial,
  immutable conflict, exact replay, permission allow/deny and v1→v2 current/history transition.
- Results: [counts and roots](counts-and-roots.md), [security](security.md),
  [performance](performance.md), [gates](gates.md).

No raw customer document, credential, connection string, access token or PII value is included.
