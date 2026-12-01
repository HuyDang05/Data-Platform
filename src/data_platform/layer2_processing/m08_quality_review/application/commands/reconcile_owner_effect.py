from data_platform.layer2_processing.m08_quality_review.domain.effects import (
    OutcomeEffect,
    OwnerReceipt,
)


def reconcile(effect: OutcomeEffect, receipt: OwnerReceipt) -> OutcomeEffect:
    return effect.reconcile(receipt)


__all__ = ["reconcile"]
