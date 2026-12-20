#!/usr/bin/env python3
"""
Suite de tests qualité / CI pour le dépôt medicaments.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent


def assert_true(cond: bool, message: str) -> None:
    if not cond:
        raise AssertionError(message)


def test_csv_integrity() -> tuple[int, int, int]:
    checks = [
        ("medicaments.csv", ["nom", "dosage", "substance", "presentation", "forme", "statut"]),
        ("aliments.csv", ["aliment", "agit_comme", "substance_liee", "composants", "effet", "niveau_preuve", "precaution", "source"]),
        ("symptomes.csv", ["symptome", "causes_possibles", "conseils", "urgence", "pathologies_associees", "source"]),
    ]
    counts: list[int] = []
    for filename, required in checks:
        path = APP_DIR / filename
        assert_true(path.exists(), f"{filename} manquant")
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        assert_true(len(rows) > 1, f"{filename} ne contient aucune donnée")
        header = [h.strip().lower() for h in rows[0]]
        for col in required:
            assert_true(col in header, f"{filename} : colonne requise '{col}' absente")
        data_rows = [r for r in rows[1:] if any(c.strip() for c in r)]
        for idx, r in enumerate(data_rows, start=2):
            assert_true(len(r) == len(header), f"{filename} ligne {idx} : {len(r)} colonnes != {len(header)}")
        counts.append(len(data_rows))
    return counts[0], counts[1], counts[2]


def test_json_parity_and_meta(med_count: int, alim_count: int, symp_count: int) -> str:
    min_json_path = APP_DIR / "data" / "medicaments.min.json"
    meta_path = APP_DIR / "data" / "meta.json"
    assert_true(min_json_path.exists(), "data/medicaments.min.json manquant (lancez scripts/build.py)")
    assert_true(meta_path.exists(), "data/meta.json manquant (lancez scripts/build.py)")

    payload = json.loads(min_json_path.read_text(encoding="utf-8"))
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    total_items = sum(len(g["i"]) for g in payload["groups"])
    assert_true(total_items == med_count, f"Désynchronisation JSON ({total_items}) vs CSV ({med_count})")
    assert_true(meta["counts"]["medicaments"] == med_count, "meta.json medicaments incorrect")
    assert_true(meta["counts"]["aliments"] == alim_count, "meta.json aliments incorrect")
    assert_true(meta["counts"]["symptomes"] == symp_count, "meta.json symptomes incorrect")
    assert_true(meta["counts"]["brands"] == len(payload["groups"]), "meta.json brands incorrect")
    return str(meta["version"])


def test_sw_and_manifest_assets(expected_version: str) -> None:
    sw_text = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert_true(
        f'const CACHE_NAME = "pharmacie-para-{expected_version}";' in sw_text,
        f"CACHE_NAME dans sw.js ne correspond pas à la version ({expected_version})",
    )

    shell_match = re.search(r"const APP_SHELL = \[(.*?)\];", sw_text, re.DOTALL)
    assert_true(shell_match is not None, "APP_SHELL introuvable dans sw.js")
    entries = re.findall(r'"([^"]+)"', shell_match.group(1))
    for entry in entries:
        if entry == "./":
            continue
        asset_path = APP_DIR / entry.removeprefix("./")
        assert_true(asset_path.exists(), f"Asset manquant dans APP_SHELL : {entry}")

    manifest = json.loads((APP_DIR / "manifest.json").read_text(encoding="utf-8"))
    for icon in manifest.get("icons", []):
        assert_true((APP_DIR / icon["src"]).exists(), f"Icône manifest manquante : {icon['src']}")


def test_security_and_tone() -> None:
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert_true("Content-Security-Policy" in html, "En-tête CSP manquant dans index.html")

    forbidden = re.compile(
        r"appelez le 15|Protection Civile|avis d'un médecin|ne remplace pas un|disclaimer",
        re.IGNORECASE,
    )
    for rel in ("index.html", "app.js", "aliments.csv", "symptomes.csv"):
        text = (APP_DIR / rel).read_text(encoding="utf-8")
        hit = forbidden.search(text)
        assert_true(hit is None, f"Texte grand public indésirable dans {rel} : '{hit.group(0) if hit else ''}'")


def main() -> int:
    med_count, alim_count, symp_count = test_csv_integrity()
    version = test_json_parity_and_meta(med_count, alim_count, symp_count)
    test_sw_and_manifest_assets(version)
    test_security_and_tone()
    print(f"TOUS LES TESTS OK ({med_count} présentations, {alim_count} aliments, {symp_count} symptômes, build {version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
