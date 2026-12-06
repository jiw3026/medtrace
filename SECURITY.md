# Security and privacy policy

## Reporting a vulnerability

Please report security issues privately via GitHub Security Advisories ("Report a vulnerability" on the
repository's Security tab) rather than public issues. **Do not include real patient data** in reports;
reproduce with synthetic data. We aim to acknowledge reports within 7 days.

## Supported versions

Only the latest released minor version receives fixes while the project is in `0.x`.

## Design commitments

* No network access and no telemetry. MedTrace never sends data anywhere.
* No runtime dependencies in the base install.
* Logging contains counts only — no identifiers, concept names or values — and the library installs only a
  `NullHandler`.
* HTML reports escape all user-provided content, embed no scripts or external resources and set a restrictive
  Content-Security-Policy. CSV exports neutralise formula injection (`=`, `+`, `-`, `@`).
* Input parsing is strict: non-standard JSON constants (`NaN`, `Infinity`) are rejected.

## Your responsibilities

Reports contain the identifiers and values you provide. Store and share them under the same rules as the
source data. MedTrace is not a medical device and does not assess clinical correctness or patient safety.
