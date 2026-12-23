#!/usr/bin/env python3
"""
Build catalog.json and materials_catalog.json from the files in printers/ and
materials/, and refresh the counts in README.md.

The catalogs are generated: edit the source files, never the catalogs. On main,
GitHub Actions runs this after every push.

Usage:
  python3 scripts/build_catalogs.py
"""

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Catalog field -> (section, field) in a material file. Order is output order.
MATERIAL_FIELDS = {
    "brand": (None, "brand"),
    "product": (None, "product"),
    "type": (None, "type"),
    "technology": (None, "technology"),
    "diameter_mm": ("specs", "diameter_mm"),
    "density": ("specs", "density_g_cm3"),
    "price_eur_kg": ("cost", "typical_price_eur_kg"),
    "price_per_kg": ("cost", "typical_price_per_kg"),
    "nozzle_min": ("specs", "nozzle_temp_min"),
    "nozzle_max": ("specs", "nozzle_temp_max"),
    "bed_min": ("specs", "bed_temp_min"),
    "bed_max": ("specs", "bed_temp_max"),
    "ease": ("specs", "ease_of_print"),
    "strength": ("specs", "strength"),
    "is_multi_color": ("specs", "is_multi_color"),
    "url": (None, "url"),
}


def load(folder):
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted((REPO_ROOT / folder).rglob("*.json"))]


def full_name(printer):
    """Files only carry full_name when it is not simply manufacturer + model."""
    return printer.get("full_name") or f"{printer['manufacturer']} {printer['model']}"


def printer_row(printer):
    return {"full_name": full_name(printer), **{k: v for k, v in printer.items() if k != "full_name"}}


def material_row(material):
    row = {}
    for name, (section, field) in MATERIAL_FIELDS.items():
        source = material.get(section, {}) if section else material
        if field in source:
            row[name] = source[field]
    return row


def write_json(name, rows):
    text = json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
    (REPO_ROOT / name).write_text(text, encoding="utf-8")


def update_readme(printers, materials):
    def count(technology):
        return sum(p["technology"] == technology for p in printers)

    fdm, sls = count("FDM"), count("SLS")
    sla = len(printers) - fdm - sls  # includes MSLA and DLP
    manufacturers = len({p["manufacturer"] for p in printers})
    brands = len({m["brand"] for m in materials})

    path = REPO_ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    for pattern, replacement in [
        (r"\*\*\d+ printers\*\* \(.*?\) from \d+ manufacturers",
         f"**{len(printers)} printers** ({fdm} FDM + {sla} SLA + {sls} SLS) from {manufacturers} manufacturers"),
        (r"\*\*\d+ materials\*\* \(.*?\) from \d+ brands",
         f"**{len(materials)} materials** (filaments, resins and powders) from {brands} brands"),
        (r"Download `materials_catalog\.json` — \d+ .*? with",
         f"Download `materials_catalog.json` — {len(materials)} filaments, resins and powders with"),
    ]:
        text, replaced = re.subn(pattern, replacement, text)
        if not replaced:
            sys.exit(f"[error] README.md has no text matching: {pattern}")
    path.write_text(text, encoding="utf-8")


def main():
    printers = sorted((printer_row(p) for p in load("printers")), key=lambda p: (p["manufacturer"], p["model"]))
    materials = sorted((material_row(m) for m in load("materials")), key=lambda m: (m["brand"], m["product"], m["technology"]))

    write_json("catalog.json", printers)
    write_json("materials_catalog.json", materials)
    update_readme(printers, materials)
    print(f"Built {len(printers)} printers and {len(materials)} materials")


if __name__ == "__main__":
    main()
