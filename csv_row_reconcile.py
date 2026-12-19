"""Check that a CSV export retains the expected keys and selected values."""
import argparse
import csv
import json
import sys
from pathlib import Path


def read_rows(path, required, key):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        if len(header) != len(set(header)) or not set(required).issubset(header):
            raise ValueError(f"{path.name}: missing required columns or duplicate header")
        index = header.index(key)
        rows = {}
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"{path.name}: column count mismatch at line {reader.line_num}")
            identity = row[index]
            if not identity.strip() or identity in rows:
                raise ValueError(f"{path.name}: blank or duplicate key at line {reader.line_num}")
            rows[identity] = dict(zip(header, row))
    return rows


def reconcile(expected, actual, key, fields):
    required = [key, *fields]
    left = read_rows(expected, required, key)
    right = read_rows(actual, required, key)
    return {
        "expected": len(left), "actual": len(right),
        "missing": sorted(left.keys() - right.keys()),
        "unexpected": sorted(right.keys() - left.keys()),
        "changed": [{ "key": identity, "field": name }
                    for identity in sorted(left.keys() & right.keys())
                    for name in fields if left[identity][name] != right[identity][name]],
    }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("expected", type=Path)
    args.add_argument("exported", type=Path)
    args.add_argument("--key", required=True)
    args.add_argument("--field", action="append", default=[])
    options = args.parse_args()
    try:
        report = reconcile(options.expected, options.exported,
                           options.key, list(dict.fromkeys(options.field)))
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return int(any(report[name] for name in ("missing", "unexpected", "changed")))


if __name__ == "__main__":
    sys.exit(main())
