import json

from data_platform.layer2.quality_review.public.v1.events import M08EventEnvelopeV1


def serialize_event(event: M08EventEnvelopeV1) -> bytes:
    payload = json.dumps(
        event.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode()
    if len(payload) > 65536:
        raise ValueError("M08 event exceeds 64 KiB")
    return payload


__all__ = ["serialize_event"]
