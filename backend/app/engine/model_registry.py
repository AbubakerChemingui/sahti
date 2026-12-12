"""Which question bank the deployed models were trained on (SRS FR-39 check 3, §10.2, SDD ModelRegistry).

The MVP's classifier (naive Bayes) and text reader (keywords) are stand-ins built at run time from
the active bundle's own likelihoods and keywords, so they fit any question bank: nothing to pin.
A trained model (ADR-04, OQ-07) will set ``TRAINED_BANK_HASH`` to the bank hash of its training data;
from then on a version whose bank differs is refused at activation.
"""
from __future__ import annotations

from typing import Optional

# None = the stand-in models, derived from the bundle being activated.
TRAINED_BANK_HASH: Optional[str] = None


def is_compatible(bank_hash: str) -> bool:
    return TRAINED_BANK_HASH is None or bank_hash == TRAINED_BANK_HASH
