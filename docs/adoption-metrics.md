# Measuring adoption after a release

How the maintainer checks whether anyone uses MedTrace. None of these numbers are collected by MedTrace itself:
the library and the Playground have no telemetry. Record a snapshot weekly in a private note — several sources keep
only recent history (GitHub traffic: 14 days).

| signal | where | what it does and does not mean |
|---|---|---|
| PyPI downloads | https://pypistats.org/packages/medtrace (or `pip install pypistats && pypistats overall medtrace`) | installs, including CI mirrors and bots — interest, not users. Compare "without mirrors" week over week |
| GitHub traffic | repository → Insights → Traffic (views, unique visitors, **unique cloners**, referrers) | who arrived and from where (e.g. LinkedIn, GeekNews, Hugging Face). Kept 14 days only |
| Stars / watchers / forks | repository front page | attention; weak signal of use |
| Issues and discussions | Issues tab; label `bug`, `enhancement` | **real users**: installation problems, wrong verdicts, missing units/concepts. Reply within a few days |
| Dependent repositories | repository → Insights → Dependency graph → Dependents; GitHub code search `"import medtrace"` or `"medtrace" path:requirements.txt` | actual integration into other projects (lags by days to weeks) |
| External pull requests | Pull requests tab | community forming |
| Hugging Face Space | Space page (likes) and Settings → analytics if shown for your plan | Playground visits; a visit is not a user |
| Hugging Face dataset | dataset page: "Downloads last month" | benchmark interest; separate from library use |
| Colab | no counts available; ask in issues/posts | — |

## Signals worth acting on first

1. Any report of a **SUPPORTED verdict that should not be SUPPORTED** — reproduce with synthetic data, add a failing
   test, fix, release a patch (see [releasing.md](releasing.md)).
2. Repeated requests for the same concept, unit or data mapping — candidates for the next minor version.
3. Installation failures on a platform — check the CI matrix covers it.

## What not to do

- Do not add analytics, tracking pixels or telemetry to the library, the Playground or the docs.
- Do not ask users to share data files; ask for synthetic reproductions (the Playground's "Copy Python code").
