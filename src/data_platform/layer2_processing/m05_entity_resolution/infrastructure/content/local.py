import hashlib
from pathlib import Path


class LocalContentStore:
    def __init__(self, root: Path | None = None) -> None:
        self._root = None if root is None else root.resolve()
        if self._root is not None:
            self._root.mkdir(parents=True, exist_ok=True)
        self.payloads: dict[tuple[str, str], bytes] = {}
        self.sealed: set[tuple[str, str]] = set()

    def _path(self, organization_id: str, checksum: str) -> Path:
        if (
            self._root is None
            or len(checksum) != 64
            or any(value in organization_id for value in ("/", "\\", ".."))
        ):
            raise ValueError("L2-M05-CONTENT-KEY-INVALID")
        organization_key = hashlib.sha256(organization_id.encode()).hexdigest()
        path = (self._root / organization_key / checksum).resolve()
        if self._root not in path.parents:
            raise ValueError("L2-M05-CONTENT-KEY-INVALID")
        return path

    def stage(self, organization_id: str, checksum: str, payload: bytes) -> str:
        if hashlib.sha256(payload).hexdigest() != checksum:
            raise ValueError("content checksum mismatch")
        if self._root is not None:
            path = self._path(organization_id, checksum)
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.read_bytes() != payload:
                raise ValueError("content checksum collision")
            path.write_bytes(payload)
            return checksum
        self.payloads[(organization_id, checksum)] = payload
        return checksum

    def read(self, organization_id: str, checksum: str) -> bytes:
        if self._root is not None:
            path = self._path(organization_id, checksum)
            if not path.is_file():
                raise ValueError("L2-M05-CONTENT-NOT-FOUND")
            return path.read_bytes()
        try:
            return self.payloads[(organization_id, checksum)]
        except KeyError as error:
            raise ValueError("L2-M05-CONTENT-NOT-FOUND") from error

    def seal(self, organization_id: str, checksum: str) -> str:
        self.read(organization_id, checksum)
        if self._root is not None:
            self._path(organization_id, checksum).with_suffix(".sealed").touch()
            return checksum
        self.sealed.add((organization_id, checksum))
        return checksum

    def cleanup(self, organization_id: str, referenced: set[str]) -> int:
        if self._root is not None:
            folder = self._root / hashlib.sha256(organization_id.encode()).hexdigest()
            removed = 0
            if not folder.is_dir():
                return 0
            for path in folder.iterdir():
                if path.suffix == ".sealed" or path.name in referenced:
                    continue
                if not path.with_suffix(".sealed").exists():
                    path.unlink()
                    removed += 1
            return removed
        targets = [
            key
            for key in self.payloads
            if key[0] == organization_id and key[1] not in referenced and key not in self.sealed
        ]
        for key in targets:
            del self.payloads[key]
        return len(targets)
