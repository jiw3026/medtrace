"""MedTrace - verify AI-generated clinical statements against structured records.

Quick start::

    from medtrace import Auditor
    report = Auditor().verify(claims, evidence, patient_id="P001", as_of="2026-01-01T12:00:00Z")
    report.summary()
    report.to_html("report.html")

MedTrace runs fully offline, sends no telemetry and has no runtime dependencies.
"""

import logging as _logging

from ._version import __version__
from .concepts import Concept, ConceptRegistry, default_registry
from .engine import Auditor
from .evidence import EvidenceIndex
from .examples import load_example
from .loaders import MIMIC_IV_LABEVENTS_FIELD_MAP, InputError, load_claims, load_evidence
from .parser import parse_claim_text, split_sentences
from .report import DISCLAIMER, Report, VerificationResult
from .schema import Claim, EvidenceRecord, Status

_logging.getLogger("medtrace").addHandler(_logging.NullHandler())

__all__ = [
    "__version__",
    "Auditor",
    "Claim",
    "EvidenceRecord",
    "Status",
    "Report",
    "VerificationResult",
    "Concept",
    "ConceptRegistry",
    "default_registry",
    "EvidenceIndex",
    "InputError",
    "load_claims",
    "load_evidence",
    "load_example",
    "parse_claim_text",
    "split_sentences",
    "MIMIC_IV_LABEVENTS_FIELD_MAP",
    "DISCLAIMER",
]
