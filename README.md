# Failover Test Center

**A repeatable approach to recovery readiness, infrastructure resilience and failover validation.**

Failover Test Center is intended to help administrators prepare a resilience exercise systematically: define the authorized scope, identify service dependencies, capture baseline conditions, plan checkpoints, validate observations and record what remains unknown.

## Project scope

| Area | Purpose |
| --- | --- |
| Readiness | Record the test objective, scope and required approvals |
| Dependency map | Identify supporting services and potential continuity gaps |
| Test plan | Define expected observations and controlled decision gates |
| Evidence | Record the actual result, time, source and uncertainty for each check |
| Recovery | Track rollback readiness and final acceptance separately from test execution |

## Current public preview

This repository contains an original generic methodology, fictional examples and a standalone offline readiness assessor, not a customer failover script or a supported live executable. The full source requires dedicated confidentiality, redistribution-rights and security review. No live failover, system change or platform acceptance is claimed.

### Run the offline assessor

The [source module](failover_assess.py) evaluates synthetic evidence against a strict checklist without operating infrastructure. See [documentation](README-OFFLINE.md), [synthetic fixture](readiness.synthetic.json), and [27 automated tests](test_failover_assess.py), passed on Linux. No outcome authorizes or executes a failover.

### Synthetic readiness worksheet

The sample has no operational targets or real test outcomes. It deliberately keeps prerequisite readiness, a test's execution state and overall acceptance separate. A missing result is not a pass.

```json
{
  "schema":"failover-test-center.synthetic-readiness/1",
  "fixture":true,
  "scope":"fictional-lab",
  "checks":[
    {"id":"authorization","readiness":"unknown","execution":"not_run","result":"unknown"},
    {"id":"dependency-review","readiness":"pending","execution":"not_run","result":"unknown"},
    {"id":"rollback-review","readiness":"pending","execution":"not_run","result":"unknown"},
    {"id":"service-continuity","readiness":"blocked","execution":"not_run","result":"unknown"}
  ],
  "overall_acceptance":"not_run"
}
```

## Design principles

- Use a separate representative lab and verified authorization.
- Treat a preview or planned action as neither approval nor execution.
- Record unsuccessful, skipped, unknown and blocked checks without obscuring them.
- Keep dependency observations and claimed service recovery distinct.
- Never publish customer identities, actual configurations, credentials or evidence collected in a real environment.

## Publication and security

Original source, documents and fictional examples are Apache-2.0. Full source publication requires a clean release tree, redistributable dependencies, privacy and security checks, and independently reviewable platform acceptance. Do not post real system evidence or sensitive information in public issues.

## Deutsch

Failover Test Center unterstützt die strukturierte Vorbereitung und Dokumentation von Wiederanlauftests. Dieses öffentliche Repository enthält allgemeine Dokumentation, fiktive Beispiele und ein eigenständiges Offline-Prüfmodul. Es führt keinen Failover aus.

## Türkçe

Failover Test Center, altyapı dayanıklılığı ve geri dönüş testlerinin planlanması ve belgelenmesi için geliştirilir. Bu depo genel dokümantasyon, sentetik örnek ve bağımsız çevrimdışı değerlendirme aracı içerir; canlı sistemde değişiklik yapmaz.

Maintainer: Baran Cennet. No vendor affiliation is implied.
