"""Offline demonstration of a failover readiness evidence gate.

This program never connects to or operates infrastructure. It only assesses
the completeness and age of explicitly synthetic, operator-reviewed inputs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

MAX_INPUT_BYTES = 16_384
MAX_AGE_DAYS = 30
CHECKS = (
    "preconditions_reviewed",
    "backup_verified",
    "restore_tested",
    "redundancy_confirmed",
    "rollback_plan_reviewed",
    "failover_test_reviewed",
)
TOP_KEYS = {"schema_version", "scenario_id", "synthetic", "as_of", "checks"}
CHECK_KEYS = {"status", "reviewed_at", "evidence_id"}
SCENARIO = re.compile(r"DEMO-[0-9]{3}", flags=re.ASCII)
EVIDENCE = re.compile(r"DEMO-E[0-9]{3}", flags=re.ASCII)
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", flags=re.ASCII)


class InvalidFixture(ValueError):
    """Raised for invalid or non-synthetic input."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise InvalidFixture(code)


def object_keys(value: object, keys: set[str], code: str) -> None:
    require(type(value) is dict and set(value) == keys, code)


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate-key")
        result[key] = value
    return result


def reject_constant(_value: str) -> object:
    raise InvalidFixture("non-finite-number")


def bounded_integer(value: str) -> int:
    # The only numeric field in the schema is schema_version.
    require(value == "1", "invalid-number")
    return 1


def reject_float(_value: str) -> object:
    raise InvalidFixture("invalid-number")


def timestamp(value: object) -> datetime:
    require(type(value) is str and STAMP.fullmatch(value) is not None, "invalid-time")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise InvalidFixture("invalid-time") from None


def read_fixture(path: Path) -> object:
    try:
        # Do not block opening a FIFO if an input is swapped after a precheck.
        # Windows does not expose O_NONBLOCK; there we retain the precheck,
        # reject non-regular objects and recheck the opened descriptor.
        nonblock = getattr(os, "O_NONBLOCK", 0)
        if not nonblock:
            require(path.is_file(), "input-unavailable")
        flags = os.O_RDONLY | nonblock | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        try:
            require(stat.S_ISREG(os.fstat(fd).st_mode), "input-unavailable")
            # A bounded direct descriptor read avoids reopening the pathname.
            chunks = []
            remaining = MAX_INPUT_BYTES + 1
            while remaining:
                chunk = os.read(fd, remaining)
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            data = b"".join(chunks)
        finally:
            os.close(fd)
    except OSError:
        raise InvalidFixture("input-unavailable") from None
    require(len(data) <= MAX_INPUT_BYTES, "input-too-large")
    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
            parse_int=bounded_integer,
            parse_float=reject_float,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise InvalidFixture("invalid-json") from None


def assess(value: object) -> dict[str, object]:
    object_keys(value, TOP_KEYS, "invalid-top-level-fields")
    require(type(value["schema_version"]) is int and value["schema_version"] == 1, "unsupported-schema")
    require(value["synthetic"] is True, "synthetic-input-required")
    scenario = value["scenario_id"]
    require(type(scenario) is str and SCENARIO.fullmatch(scenario) is not None, "invalid-synthetic-scenario-id")
    as_of = timestamp(value["as_of"])
    checks = value["checks"]
    object_keys(checks, set(CHECKS), "invalid-check-fields")
    results = []
    evidence_ids = set()
    for name in CHECKS:
        item = checks[name]
        object_keys(item, CHECK_KEYS, "invalid-evidence-fields")
        status = item["status"]
        require(type(status) is str and status in ("pass", "fail", "unknown"), "invalid-check-status")
        evidence_id = item["evidence_id"]
        reviewed_at = item["reviewed_at"]
        if status == "unknown":
            require(reviewed_at is None and evidence_id is None, "unknown-must-not-claim-evidence")
            result, reason = "unknown", "no-reviewed-evidence"
        else:
            require(type(evidence_id) is str and EVIDENCE.fullmatch(evidence_id) is not None, "invalid-synthetic-evidence-id")
            require(evidence_id not in evidence_ids, "duplicate-evidence-id")
            evidence_ids.add(evidence_id)
            checked = timestamp(reviewed_at)
            require(checked <= as_of, "future-evidence")
            if status == "fail":
                result, reason = "blocked", "operator-reported-failure"
            elif as_of - checked > timedelta(days=MAX_AGE_DAYS):
                result, reason = "unknown", "reviewed-evidence-stale"
            else:
                result, reason = "complete", "recent-operator-reported-pass"
        results.append({"check": name, "assessment": result, "reason": reason, "evidence_id": evidence_id})
    labels = {item["assessment"] for item in results}
    overall = "blocked" if "blocked" in labels else "unknown" if "unknown" in labels else "ready-for-human-review"
    return {
        "schema_version": 1,
        "scenario_id": scenario,
        "as_of": value["as_of"],
        "assessment": overall,
        "execution_authorized": False,
        "checks": results,
        "notice": "Synthetic evidence only. No live verification or execution approval.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="Local synthetic JSON fixture")
    args = parser.parse_args(argv)
    try:
        result = assess(read_fixture(args.fixture))
    except InvalidFixture as error:
        # Only fixed internal error codes are emitted; never echo input or paths.
        print(json.dumps({"assessment": "blocked", "error": str(error), "execution_authorized": False}, sort_keys=True))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return {"ready-for-human-review": 0, "unknown": 3, "blocked": 1}[result["assessment"]]


if __name__ == "__main__":
    sys.exit(main())
