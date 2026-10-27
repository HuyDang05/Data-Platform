# L2-M03 Document Content Extraction

Implements the capability-gated MVP extraction path for published Google Drive uploaded files:
PDF (`pypdf==6.21.2`), DOCX (`python-docx==1.2.0`) and strict UTF-8 TXT.

The module verifies immutable provider identity (`version`, `modifiedTime`, mandatory MD5 and
full-file SHA-256), routes by MIME plus validated signature, emits complete-only document versions,
elements and stable citations, and owns parser provenance/checkpoints. Extracted prompt-like text is
inert content. No LLM or business interpretation exists here.

OCR, image extraction, Google-native documents, CSV, SharePoint and S3 are excluded. The local
content adapter is development/checkpoint-only and is rejected in production. Runtime registration
is inert unless the contract bridge, Layer 1 file-reader v2 and M03 checkpoint gates are explicitly
enabled. This implementation does not by itself promote CP-L2-01 or CP-L2-02.
