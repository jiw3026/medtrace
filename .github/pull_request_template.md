## What and why

## Checks
- [ ] Tests added first for every behaviour change (a failing test that this PR makes pass)
- [ ] `python -m pytest` and `ruff check src tests` pass locally
- [ ] If a safety rule changed: `python scripts/mutation_check.py` reports all mutations KILLED
- [ ] Docs updated (`docs/rules.md`, `docs/limitations.md`, CHANGELOG) where behaviour changed
- [ ] No real patient data, credentials or restricted datasets (MIMIC/eICU rows) anywhere in the diff
