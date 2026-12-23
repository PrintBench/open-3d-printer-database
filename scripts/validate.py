#!/usr/bin/env python3
"""
Validate printer and material files against their schemas.

Usage:
  pip install jsonschema
  python3 scripts/validate.py                       # everything, plus duplicate checks
  python3 scripts/validate.py printers/fdm/x/y.json # specific files
"""

import json
import sys
from pathlib import Path

try:
    from jsonschema import Draft202012Validator
except ImportError:
    sys.exit("[error] jsonschema is required: pip install jsonschema")

from build_catalogs import REPO_ROOT, full_name


def load_validator(name):
    schema = json.loads((REPO_ROOT / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def maintenance_errors(printer):
    """Checks that JSON Schema cannot express."""
    seen = set()
    for task in printer.get("maintenance", {}).get("tasks", []):
        if task["id"] in seen:
            yield f"maintenance: duplicate task id '{task['id']}'"
        seen.add(task["id"])
        for interval in task.get("intervals", []):
            if interval.get("every_max", float("inf")) <= interval["every"]:
                yield f"maintenance: '{task['id']}' has every_max <= every"


def identities(entry):
    """Names that no other entry may share."""
    if "brand" in entry:
        return [("material", entry["brand"].lower(), entry["product"].lower(), entry["technology"])]
    return [
        ("printer", entry["manufacturer"].lower(), entry["model"].lower()),
        ("printer full_name", full_name(entry).lower()),
    ]


def validate(path, validators, seen):
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [str(error)]

    kind = "materials" if isinstance(entry, dict) and "brand" in entry else "printers"
    errors = [
        f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"
        for e in validators[kind].iter_errors(entry)
    ]
    if errors:
        return errors

    errors = list(maintenance_errors(entry))
    for identity in identities(entry):
        if identity in seen:
            errors.append(f"duplicate {' / '.join(identity)}, already in {seen[identity]}")
        seen.setdefault(identity, path)
    return errors


def main():
    validators = {"printers": load_validator("schema.json"), "materials": load_validator("material_schema.json")}
    paths = [Path(arg) for arg in sys.argv[1:]] or [
        path for folder in validators for path in sorted((REPO_ROOT / folder).rglob("*.json"))
    ]

    seen = {}
    failed = 0
    for path in paths:
        errors = validate(path, validators, seen)
        failed += bool(errors)
        for error in errors:
            print(f"[error] {path}: {error}")

    print(f"{len(paths) - failed} of {len(paths)} files valid")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
