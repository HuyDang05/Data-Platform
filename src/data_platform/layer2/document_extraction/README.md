# L2-M03 Document Content Extraction

M03 extracts the content of published Google Drive files into immutable document versions with
ordered elements and stable citations. Implemented formats: **PDF** (`pypdf==6.21.2`), **DOCX**
(`python-docx==1.2.0`) and strict **UTF-8 TXT**. OCR, images, Google-native documents, CSV,
SharePoint and S3 are not implemented. M03 never interprets content; prompt-like text in a document
is inert data. There is no LLM in M03.

## Step

Driven by an M01 step command (queue `layer2.m03.document-extraction.v1`, two worker processes):

1. `MaterializeFile` reads the file through Layer 1's public immutable file reader v2 and verifies
   the provider identity (`version`, `modifiedTime`), mandatory MD5 and the full-file SHA-256.
2. `RouteFile` routes by declared MIME **and** validated file signature.
3. `ExtractNextUnit` parses in a spawned subprocess (`infrastructure/parsers/process_runner.py`)
   with limits from `domain/policy.py`: file ≤ 100 MiB, unit ≤ 8 MiB / 500 elements, parser timeout
   30 s, PDF ≤ 10 000 pages, DOCX zip-bomb guards (expanded size, ratio, entries, path depth).
4. `SealDocument` writes a complete-only `DocumentVersionV1` with ordered `DocumentElementV1` and
   `CitationLocatorV1` (PDF page; DOCX paragraph or table/row/cell ordinal), parser provenance and checkpoints, then reports the
   extraction batch reference to M01.

## Public surface

`public/v1`: documents, elements, citations, checkpoints, capabilities, and the sealed-root reader
(`read_extraction_page`, `resolve_extraction_batch_reference`). M04 must keep the M03 citation, raw
file and parser lineage.

## Storage

Extracted content: encrypted object store (local adapter for development only). Metadata:
`layer2_processing.m03_*` (migration `l2m03_0001`).

Thesis dataset: 120 PDFs from Google Drive.
