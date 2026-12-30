# Failover Test Center: offline readiness assessor

This independently authored Python demonstration reviews the completeness of a
synthetic failover checklist. It does not implement failover, administer
systems, collect evidence, or check whether a reported result is true.

## Run locally

Requires Python 3.10+ and uses only the standard library. No installation,
internet access, credentials, or privileged execution is needed.

```sh
python3 failover_assess.py readiness.synthetic.json
python3 -m unittest discover -v
```

The example is fictional. It is intentionally not an actual infrastructure
report. All six checks require an explicit operator-reported status and a
synthetic evidence identifier for pass/fail. Missing reviewed evidence must be
represented as `unknown`, with null timestamp and identifier. The scenario and
evidence identifiers must match the documented DEMO formats; arbitrary fields,
hostnames, addresses, account identities and free-text notes are not accepted.
The input file is limited to 16 KiB, unique JSON keys and a fixed six-check
schema. Only regular files are accepted; non-blocking descriptor opening is
used where supported. On platforms without that flag, including Windows, the
path precheck and descriptor check are used, so avoid untrusted writable input
directories. A pass older than 30 days relative to the fixture's explicit UTC
assessment timestamp is unknown. A reported failure remains blocked until
replaced by new operator-reviewed evidence. Future timestamps are invalid.

| Exit code | Assessment |
|---|---|
| 0 | All synthetic check claims complete; ready for human review |
| 1 | At least one reported failure |
| 2 | Invalid input; blocked |
| 3 | Evidence missing or stale |

No outcome authorizes any operation. The assessment timestamp is supplied by the
fixture to keep results deterministic, not to establish today's readiness.
No signatures or independent verification are provided. Do not use the tool as
a substitute for an approved test plan, permission, change control, backups,
recovery validation, or a qualified operator. Windows and live system testing
are neither required nor performed by this offline demonstration.
