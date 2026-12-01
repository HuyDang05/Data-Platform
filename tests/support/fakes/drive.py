"""A local Drive boundary double: metadata and byte ranges, without Google network calls."""

from hashlib import md5
from pathlib import Path


class LocalDrive:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files = {
            "fixture-pdf": ("normal.pdf", "application/pdf"),
            "fixture-docx": (
                "normal.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
            "fixture-txt": ("normal.txt", "text/plain"),
        }

    def file_metadata(self, file_id: str) -> dict:
        if file_id == "fixture-folder":
            return dict(
                id=file_id,
                name="Synthetic folder",
                mimeType="application/vnd.google-apps.folder",
                trashed=False,
                version="1",
                modifiedTime="2026-12-01T00:00:00Z",
                capabilities={"canListChildren": True},
            )
        name, mime = self.files[file_id]
        content = (self.root / name).read_bytes()
        return dict(
            id=file_id,
            name=name,
            mimeType=mime,
            size=str(len(content)),
            version="1",
            modifiedTime="2026-12-01T00:00:00Z",
            trashed=False,
            parents=["fixture-folder"],
            capabilities={"canDownload": True},
            md5Checksum=md5(content, usedforsecurity=False).hexdigest(),
        )

    def get_file(self, **kwargs: object) -> dict:
        return self.file_metadata(str(kwargs["fileId"]))

    def list_files(self, **kwargs: object) -> dict:
        offset = int(str(kwargs.get("pageToken") or 0))
        size = int(str(kwargs.get("pageSize") or 100))
        all_files = [self.file_metadata(file_id) for file_id in self.files]
        response = {"files": all_files[offset : offset + size]}
        if offset + size < len(all_files):
            response["nextPageToken"] = str(offset + size)
        return response

    def read_range(self, file_id: str, start: int, end_exclusive: int) -> bytes:
        name, _ = self.files[file_id]
        return (self.root / name).read_bytes()[start:end_exclusive]

    def close(self) -> None:
        pass
