"""Maintain reviewed public singles and derive the three distinct best athletes per lift."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import re
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
LIFTS = ("squat", "bench_press", "deadlift")
FIELDS = {"recordID", "athleteID", "alias", "lift", "kg"}
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def uuid_field(value, version):
    try:
        parsed = UUID(value)
        return parsed.version == version and str(parsed) == value
    except (ValueError, TypeError, AttributeError):
        return False


def timestamp(value):
    require(isinstance(value, str), "Invalid UTC approval timestamp.")
    try:
        return datetime.strptime(value, STAMP)
    except ValueError:
        raise ValueError("Invalid UTC approval timestamp.") from None


def public_fields(data):
    require(uuid_field(data.get("recordID"), 8), "Use the public record ID from the review tool.")
    require(uuid_field(data.get("athleteID"), 4), "Use a separate public athlete UUID.")
    alias = data.get("alias")
    require(isinstance(alias, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]{1,23}", alias)
            and alias == alias.strip(), "Use a 2–24 character pseudonym starting with an ASCII letter.")
    require(data.get("lift") in LIFTS, "Unsupported lift.")
    n = data.get("kg")
    require(type(n) in (int, float, Decimal), "Kilograms must be numeric.")
    try:
        kg = Decimal(str(n))
        require(kg.is_finite() and 0 < kg <= 1000 and kg == kg.quantize(Decimal(".01")),
                "Weight must be positive, at most 1000 kg, and measured to at most two decimal places.")
    except InvalidOperation:
        raise ValueError("Invalid weight.") from None
    result = {k: data[k] for k in FIELDS}
    result["kg"] = int(kg) if kg == kg.to_integral_value() else float(kg)
    return result


def validate(ledger):
    require(type(ledger) is dict and set(ledger) == {"version", "updatedAt", "records", "retiredRecordIDs"}
            and ledger["version"] == 1, "Unknown public ledger format.")
    timestamp(ledger["updatedAt"])
    rows = ledger["records"]
    retired = ledger["retiredRecordIDs"]
    require(isinstance(rows, list) and isinstance(retired, list), "Invalid public ledger collections.")
    require(all(uuid_field(x, 8) for x in retired) and len(set(retired)) == len(retired), "Invalid retired ID list.")
    seen = set(retired)
    for row in rows:
        require(isinstance(row, dict) and set(row) == FIELDS | {"approvedAt","revision"}, "Unexpected public record fields.")
        public_fields(row)
        timestamp(row["approvedAt"])
        require(type(row["revision"]) is int and row["revision"] >= 1, "Invalid record revision.")
        require(row["recordID"] not in seen, "Duplicate or retired public record.")
        seen.add(row["recordID"])
    return ledger


def apply(ledger, command, now):
    validate(ledger)
    timestamp(now)
    require(isinstance(command, dict), "Expected a review action object.")
    if command == {"action": "verify"}:
        return deepcopy(ledger)
    action = command.get("action")
    fields = {"approve": FIELDS | {"action"}, "correct": FIELDS | {"action", "expectedRevision"},
              "remove": {"action", "recordID", "expectedRevision"}}
    require(isinstance(action,str) and action in fields and set(command) == fields[action],
            "Unexpected review fields. Submit only the public tool output.")
    record_id = command["recordID"]
    require(uuid_field(record_id, 8), "Invalid public record identifier.")
    if action != "approve":
        require(type(command["expectedRevision"]) is int and command["expectedRevision"] >= 1, "An existing revision is required.")
    result = deepcopy(ledger)
    rows = result["records"]
    row = next((r for r in rows if r["recordID"] == record_id), None)
    retired = result["retiredRecordIDs"]
    if action == "remove":
        if record_id in retired:
            return result
        require(row is not None, "No active verified record with this ID.")
        require(row["revision"] == command["expectedRevision"], "Record changed; review its current revision.")
        rows.remove(row)
        retired.append(record_id)
        retired.sort()
    else:
        values = public_fields(command)
        require(record_id not in retired, "The record was withdrawn; a stale approval cannot restore it.")
        if row and all(row[k] == values[k] for k in FIELDS):
            return result
        if action == "approve":
            require(row is None, "A different approval already exists for this submission.")
            rows.append(dict(values, approvedAt=now, revision=1))
        else:
            require(row is not None, "No active record with this ID to correct.")
            require(row["revision"] == command["expectedRevision"], "Record changed; review its current revision.")
            row.update(values, revision=row["revision"] + 1)
        rows.sort(key=lambda r:r["recordID"])
    result["updatedAt"] = max(now, ledger["updatedAt"])
    return validate(result)


def feed(ledger):
    validate(ledger)
    lifts = {}
    for name in LIFTS:
        rows = sorted((r for r in ledger["records"] if r["lift"] == name),
                      key=lambda r: (-r["kg"], r["approvedAt"], r["athleteID"], r["recordID"]))
        best = []
        seen = set()
        for row in rows:
            if row["athleteID"] in seen:
                continue
            seen.add(row["athleteID"])
            best.append({key: row[key] for key in ("athleteID", "alias", "kg")} | {"rank":len(best)+1})
            if len(best) == 3:
                break
        lifts[name] = best
    return {"version":1, "updatedAt":ledger["updatedAt"], "lifts":lifts}


def unique_fields(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "Duplicate field in public JSON.")
        result[k] = v
    return result


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")


def main():
    ledger_path = ROOT/"moderation"/"approved.json"
    feed_path = ROOT/"leaderboard.json"
    ledger = json.loads(ledger_path.read_text(), object_pairs_hook=unique_fields)
    require(json.loads(feed_path.read_text(), object_pairs_hook=unique_fields) == feed(ledger), "Feed differs from its public ledger.")
    if sys.argv[1:] == ["--check"]:
        print("Verified approved records and all three top-three rankings.")
        return
    require(not sys.argv[1:], "Unexpected arguments.")
    raw = os.environ.get("REVIEW_ACTION", "")
    require(len(raw) <= 1200, "Expected a short public change from the moderation helper.")
    command = json.loads(raw, object_pairs_hook=unique_fields, parse_float=Decimal)
    result = apply(ledger, command, datetime.now(timezone.utc).strftime(STAMP))
    if result == ledger:
        if command.get("action") == "verify":
            print("Verified the approved ledger and its published feed. No record change requested.")
        else:
            print("This reviewed change is already represented in the current standings.")
        return
    write(ledger_path, result)
    write(feed_path, feed(result))
    print("Updated verified records and recomputed the public standings.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        # Do not echo input or arbitrary Apple/email material. All explicit errors above are fixed.
        if type(error) is ValueError:
            print(str(error), file=sys.stderr)
        else:
            print("Invalid public leaderboard action or ledger.", file=sys.stderr)
        sys.exit(1)
