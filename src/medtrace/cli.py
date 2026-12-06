"""Command line interface: ``medtrace verify | example | concepts | parse``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from ._version import __version__
from .concepts import ConceptRegistry
from .engine import Auditor
from .loaders import MIMIC_IV_LABEVENTS_FIELD_MAP, InputError, load_claims, load_evidence
from .parser import parse_claim_text, split_sentences
from .schema import Status
from .timeutil import TimeParseError

EXIT_OK = 0
EXIT_FAIL_ON = 1
EXIT_INPUT_ERROR = 2

_PRESETS = {"mimic-iv-labevents": MIMIC_IV_LABEVENTS_FIELD_MAP}


def _parse_map(pairs: Optional[Sequence[str]], preset: Optional[str]) -> Optional[Dict[str, str]]:
    out: Dict[str, str] = {}
    if preset:
        out.update(_PRESETS[preset])
    for p in pairs or []:
        if "=" not in p:
            raise InputError(f"--map expects SOURCE=FIELD, got {p!r}")
        src, dst = p.split("=", 1)
        out[src.strip()] = dst.strip()
    return out or None


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="medtrace",
        description="Verify AI-generated clinical claims against structured records (offline).",
    )
    ap.add_argument("--version", action="version", version=f"medtrace {__version__}")
    sub = ap.add_subparsers(dest="command")

    v = sub.add_parser("verify", help="verify claims against evidence")
    v.add_argument("claims", help="claims file (.json, .jsonl, .csv, .tsv)")
    v.add_argument("evidence", help="evidence file (.json, .jsonl, .csv, .tsv)")
    v.add_argument("--patient-id", help="target patient (omit to use per-claim patient_id)")
    v.add_argument("--encounter-id", help="restrict to one encounter/admission")
    v.add_argument("--as-of", help="reference time, ISO 8601 with offset (e.g. 2026-01-01T12:00:00Z)")
    v.add_argument("--assume-timezone", help="timezone for naive timestamps (UTC, +09:00, Asia/Seoul)")
    v.add_argument("--precision", choices=["reported", "exact"], default="reported")
    v.add_argument("--observed-at-tolerance", type=float, default=0.0, metavar="MINUTES")
    v.add_argument("--future-match", choices=["contradict", "insufficient"], default="contradict")
    v.add_argument("--map", action="append", metavar="SOURCE=FIELD",
                   help="rename an evidence column (repeatable), e.g. --map subject_id=patient_id")
    v.add_argument("--preset", choices=sorted(_PRESETS), help="evidence column preset")
    v.add_argument("--json", dest="json_out", help="write JSON report")
    v.add_argument("--html", dest="html_out", help="write HTML report")
    v.add_argument("--csv", dest="csv_out", help="write CSV summary")
    v.add_argument("--fail-on", action="append", choices=[s.value for s in Status], default=[],
                   help="exit with code 1 if any claim has this status (repeatable)")
    v.add_argument("-q", "--quiet", action="store_true", help="do not print the summary")

    e = sub.add_parser("example", help="write synthetic example files and print a demo command")
    e.add_argument("--out", default="medtrace_example", help="output directory")
    e.add_argument("--run", action="store_true", help="also run the verification and write reports")

    sub.add_parser("concepts", help="list built-in clinical concepts")

    p = sub.add_parser("parse", help="show how the limited text parser interprets sentences")
    p.add_argument("text", help="text to parse")
    return ap


def _configure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(errors="replace")
            except Exception:  # pragma: no cover
                pass


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return _main(argv)
    except BrokenPipeError:  # e.g. `medtrace concepts | head`
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, ValueError):  # pragma: no cover
            pass
        return EXIT_OK


def _main(argv: Optional[List[str]] = None) -> int:
    _configure_stdout()
    ap = _build_parser()
    args = ap.parse_args(argv)
    if args.command is None:
        ap.print_help()
        return EXIT_OK
    try:
        if args.command == "verify":
            return _cmd_verify(args)
        if args.command == "example":
            return _cmd_example(args)
        if args.command == "concepts":
            for c in ConceptRegistry().concepts():
                dims = ",".join(c.dimensions)
                print(f"{c.id:<26} unit={c.canonical_unit or '-':<8} dims={dims}  aliases={', '.join(c.aliases)}")
            return EXIT_OK
        if args.command == "parse":
            reg = ConceptRegistry()
            for s in split_sentences(args.text):
                claim, why = parse_claim_text(s, reg)
                if claim is None:
                    print(json.dumps({"text": s, "parsed": False, "reason": why}, ensure_ascii=False))
                else:
                    d = {k: v for k, v in claim.to_dict().items() if v not in (None, {}, "")}
                    print(json.dumps({"text": s, "parsed": True, "claim": d}, ensure_ascii=False))
            return EXIT_OK
    except (InputError, TimeParseError, ValueError) as exc:
        print(f"medtrace: error: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    return EXIT_OK  # pragma: no cover


def _cmd_verify(args: argparse.Namespace) -> int:
    fmap = _parse_map(args.map, args.preset)
    claims = load_claims(args.claims)
    evidence = load_evidence(args.evidence, field_map=fmap)
    auditor = Auditor(assume_timezone=args.assume_timezone, precision=args.precision,
                      observed_at_tolerance_minutes=args.observed_at_tolerance,
                      future_match_policy=args.future_match)
    report = auditor.verify(claims, evidence, patient_id=args.patient_id,
                            encounter_id=args.encounter_id, as_of=args.as_of)
    if not args.quiet:
        report.summary()
    for path, fn in ((args.json_out, report.to_json), (args.html_out, report.to_html),
                     (args.csv_out, report.to_csv)):
        if path:
            fn(path)
            if not args.quiet:
                print(f"wrote {path}")
    if args.fail_on and any(r.status.value in args.fail_on for r in report):
        return EXIT_FAIL_ON
    return EXIT_OK


def _cmd_example(args: argparse.Namespace) -> int:
    from .examples import EXAMPLE_AS_OF, EXAMPLE_ENCOUNTER_ID, EXAMPLE_PATIENT_ID, write_example
    claims_p, evidence_p = write_example(args.out)
    cmd = (f"medtrace verify {claims_p} {evidence_p} --patient-id {EXAMPLE_PATIENT_ID} "
           f"--encounter-id {EXAMPLE_ENCOUNTER_ID} --as-of {EXAMPLE_AS_OF} "
           f"--json {Path(args.out) / 'report.json'} --html {Path(args.out) / 'report.html'}")
    print(f"wrote {claims_p}\nwrote {evidence_p}\n\nrun:\n  {cmd}")
    if args.run:
        ns = argparse.Namespace(
            claims=str(claims_p), evidence=str(evidence_p), patient_id=EXAMPLE_PATIENT_ID,
            encounter_id=EXAMPLE_ENCOUNTER_ID, as_of=EXAMPLE_AS_OF, assume_timezone=None,
            precision="reported", observed_at_tolerance=0.0, future_match="contradict", map=None, preset=None,
            json_out=str(Path(args.out) / "report.json"), html_out=str(Path(args.out) / "report.html"),
            csv_out=str(Path(args.out) / "report.csv"), fail_on=[], quiet=False)
        return _cmd_verify(ns)
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
