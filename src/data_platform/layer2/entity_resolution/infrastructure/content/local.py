import hashlib


class LocalContentStore:
    def __init__(self) -> None:
        self.payloads: dict[tuple[str, str], bytes] = {}
        self.sealed: set[tuple[str, str]] = set()

    def stage(self, organization_id: str, checksum: str, payload: bytes) -> str:
        if hashlib.sha256(payload).hexdigest() != checksum:
            raise ValueError("content checksum mismatch")
        self.payloads[(organization_id, checksum)] = payload
        return checksum

    def read(self, organization_id: str, checksum: str) -> bytes:
        try:
            return self.payloads[(organization_id, checksum)]
        except KeyError as error:
            raise ValueError("L2-M05-CONTENT-NOT-FOUND") from error

    def seal(self, organization_id: str, checksum: str) -> str:
        self.read(organization_id, checksum)
        self.sealed.add((organization_id, checksum))
        return checksum

    def cleanup(self, organization_id: str, referenced: set[str]) -> int:
        targets = [
            key
            for key in self.payloads
            if key[0] == organization_id and key[1] not in referenced and key not in self.sealed
        ]
        for key in targets:
            del self.payloads[key]
        return len(targets)
