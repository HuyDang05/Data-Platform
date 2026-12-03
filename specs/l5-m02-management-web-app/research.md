<!-- as-built-note -->
> **Ghi chú as-built (2026-12-03).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Ban đầu chỉ là console quản lý nguồn; nay phủ 31 màn hình cho Layer 1–4.
> - Thêm đăng nhập và khóa theo vai (2026-12-03): danh tính không còn chỉnh tay ở Settings khi gateway ở chế độ `accounts`.
> - Đã gỡ trang soạn JSON chính sách M04 và các thư viện không dùng.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L5-M02 Management Web Application

## Dependency baseline

**Decision**: Pin exact package versions compatible with local Node.js 23.7.0 and commit npm's
lockfile. React and application libraries use stable releases current on 2026-10-15. TypeScript,
Vite and Vitest use the newest tested compatible versions in this repository; Vitest 4 was rejected
because its declared engine excludes Node 23.

**Rationale**: Reproducibility and contract generation require identical tooling in local and CI.
The selected toolchain requires modern Node and is supported by the current runtime.

**Alternatives considered**: caret ranges (rejected because installs drift); Next.js (outside scope);
older React/Vite generations (no repository compatibility need justifies them).

## OpenAPI client

**Decision**: Generate TypeScript types from the canonical L5-M01 OpenAPI document with
`openapi-typescript`, and use `openapi-fetch` as the typed runtime client. Validate received JSON
with Zod at the trust boundary.

**Rationale**: Response types remain contract-generated while runtime validation catches malformed
or incomplete gateway payloads. A checked generation command makes drift visible.

**Alternatives considered**: handwritten response interfaces (duplicates the contract); a large
template code generator (unnecessary surface); calling owner modules/providers (boundary violation).

## Routing and inactive destinations

**Decision**: Use explicit browser routes for `/dashboard`, `/connectors`, and
`/connectors/:connectorKey`. Planned IA destinations render as disabled navigation descriptions,
not links or placeholder routes. `/` redirects to `/dashboard`; unknown paths show a real not-found.

**Rationale**: Deep links work and the interface never suggests that an unimplemented workflow can
be completed.

## Query and failure semantics

**Decision**: Queries retain successful data during background refresh, label it stale while
fetching, retry once for transient reads, and expose normalized Vietnamese Problem Details. No
browser mutation or auto-discovery exists in this increment.

**Rationale**: This is honest about freshness and avoids masking backend errors with fixtures.

## Visual system and accessibility

**Decision**: Apply Ant Design custom tokens with a white canvas, ocean-blue primary and navy
sidebar. Use only `@ant-design/icons`, semantic HTML, visible focus, Vietnamese labels and a
responsive collapsed/mobile drawer pattern.

**Rationale**: The result is cohesive and accessible without copying OpenMetadata branding.

## Verification and rollback

**Decision**: Vitest/Testing Library cover logic and components; axe smoke tests cover key routes;
Playwright drives Vite against a real in-process L5-M01 preview and records GET-only network evidence
plus screenshots. Legacy static files remain byte-for-byte intact with a deprecation/rollback note.

**Rationale**: Browser evidence proves the intended boundary and protects the rollback path.
