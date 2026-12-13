"""Validate exported report files against the published 2020-12 schema."""
from pathlib import Path
import json
import sys

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]


def main(paths):
    schema = json.loads((ROOT / "schemas/report.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for path in paths:
        validator.validate(json.loads(Path(path).read_text(encoding="utf-8")))
        print(f"Valid: {path}")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        raise SystemExit("Usage: python tools/validate_reports.py REPORT.json ...")
    main(sys.argv[1:])
