"""Check that a CSV export retains the expected keys and selected values."""
import argparse
from contextlib import contextmanager
import csv
import io
import json
from decimal import Decimal, InvalidOperation
import re
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile


@contextmanager
def open_csv(path, member):
    if member is None:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            yield stream
        return
    with ZipFile(path) as archive:
        matches = [entry for entry in archive.infolist() if entry.filename == member]
        if len(matches) != 1 or matches[0].is_dir():
            raise ValueError(f"{path.name}: expected exactly one file named {member!r}")
        entry = matches[0]
        if entry.file_size > 32 * 1024 * 1024 or entry.flag_bits & 1:
            raise ValueError(f"{path.name}: CSV member too large or encrypted")
        with archive.open(entry) as payload:
            with io.TextIOWrapper(payload, encoding="utf-8-sig", newline="") as stream:
                yield stream


def read_rows(path, required, key, member=None):
    with open_csv(path, member) as stream:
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


NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?%?")

def decimal_cell(value, file, name):
    if value == "":
        return None
    try:
        if len(value) > 128 or not NUMBER.fullmatch(value):
            raise InvalidOperation
        percent = value.endswith("%")
        return Decimal(value[:-1] if percent else value), percent
    except InvalidOperation as exc:
        raise ValueError(f"{file.name}: invalid decimal in column {name}") from exc


def reconcile(expected, actual, key, fields, decimal_fields=(), *, member=None, window_limit=None, reported_total=None):
    required = [key, *fields, *decimal_fields]
    left = read_rows(expected, required, key)
    right = read_rows(actual, required, key, member)
    full_count = len(left)
    if window_limit is not None:
        if type(window_limit) is not int or window_limit < 1 or type(reported_total) is not int or reported_total < 0:
            raise ValueError("window requires a positive limit and a nonnegative reported total")
        left = dict(list(left.items())[:window_limit])
    elif reported_total is not None:
        raise ValueError("reported total requires a window limit")
    left_values = {identity: {name: decimal_cell(row[name], expected, name) for name in decimal_fields}
                   for identity, row in left.items()}
    right_values = {identity: {name: decimal_cell(row[name], actual, name) for name in decimal_fields}
                    for identity, row in right.items()}
    report = {
        "expected": len(left), "actual": len(right),
        "missing": sorted(left.keys() - right.keys()),
        "unexpected": sorted(right.keys() - left.keys()),
        "changed": [{ "key": identity, "field": name }
                    for identity in sorted(left.keys() & right.keys())
                    for name in [*fields, *decimal_fields]
                    if (left_values[identity][name] != right_values[identity][name]
                        if name in decimal_fields else left[identity][name] != right[identity][name])],
    }
    if window_limit is not None:
        report["window"] = {
            "limit": window_limit,
            "full_count": full_count,
            "reported_total": reported_total,
            "total_mismatch": full_count != reported_total,
            "order_mismatch": list(left) != list(right),
        }
    return report


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("expected", type=Path)
    args.add_argument("exported", type=Path)
    args.add_argument("--key", required=True)
    args.add_argument("--field", action="append", default=[])
    args.add_argument("--decimal-field", action="append", default=[])
    args.add_argument("--zip-member", help="exact CSV member name when exported is a ZIP archive")
    args.add_argument("--window-limit", type=int)
    args.add_argument("--reported-total", type=int)
    options = args.parse_args()
    try:
        decimal_fields = tuple(dict.fromkeys(options.decimal_field))
        fields = list(dict.fromkeys(options.field))
        if set(fields) & set(decimal_fields) or options.key in decimal_fields:
            raise ValueError("decimal columns must be distinct from exact columns and the key")
        report = reconcile(options.expected, options.exported, options.key, fields, decimal_fields,
                           member=options.zip_member, window_limit=options.window_limit, reported_total=options.reported_total)
    except (OSError, UnicodeError, csv.Error, ValueError, BadZipFile, NotImplementedError) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    window = report.get("window", {})
    return int(any(report[name] for name in ("missing", "unexpected", "changed"))
               or window.get("total_mismatch", False) or window.get("order_mismatch", False))


if __name__ == "__main__":
    sys.exit(main())
