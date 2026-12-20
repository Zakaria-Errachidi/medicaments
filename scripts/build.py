#!/usr/bin/env python3
"""
Pipeline de validation et d'optimisation des données pour l'application
Abdelouahhab ERRACHIDI Para (Taza, Maroc).
Intègre les clés DCI canoniques (sans sel), les familles thérapeutiques OMS/ATC
et les équivalences de marques étrangères fréquentes (ex. Dafalgan -> Paracétamol).
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

from families import FOREIGN_BRAND_ALIASES, canonical_dci_key, classify_family

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"


def normalize_text(value: str) -> str:
    nfd = unicodedata.normalize("NFD", value or "")
    no_accents = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    cleaned = re.sub(r"[^a-z0-9\s]", " ", no_accents.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def classify_status_code(statut: str) -> str:
    norm = normalize_text(statut)
    if norm == "commercialise":
        return "a"
    if (
        "non commercialise" in norm
        or "retire" in norm
        or "suspendu" in norm
        or any(k in norm for k in ("rupture", "indisponible", "arret"))
    ):
        return "u"
    return "r"


def read_and_validate_csv(path: Path, required_columns: list[str], unique_col: str | None = None) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))

    if not rows:
        raise ValueError(f"{path.name} est vide.")

    header = [h.strip().lower() for h in rows[0]]
    missing = [c for c in required_columns if c not in header]
    if missing:
        raise ValueError(f"{path.name} : colonnes manquantes {missing}")

    records: list[dict[str, str]] = []
    seen_keys: set[str] = set()
    for line_no, raw in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in raw):
            continue
        if len(raw) != len(header):
            raise ValueError(f"{path.name} ligne {line_no} : {len(raw)} colonnes au lieu de {len(header)}")
        obj = {header[i]: raw[i].strip() for i in range(len(header))}
        if unique_col:
            key = normalize_text(obj[unique_col])
            if key in seen_keys:
                raise ValueError(f"{path.name} ligne {line_no} : doublon détecté sur '{obj[unique_col]}'")
            seen_keys.add(key)
        records.append(obj)

    return records


def build_grouped_medicaments(med_rows: list[dict[str, str]]) -> tuple[dict, dict]:
    status_list: list[str] = []
    status_cats: list[str] = []
    status_to_idx: dict[str, int] = {}
    forme_list: list[str] = []
    forme_to_idx: dict[str, int] = {}
    family_list: list[str] = []
    family_to_idx: dict[str, int] = {}
    groups_map: OrderedDict[tuple[str, str], dict] = OrderedDict()

    totals = {"total": 0, "available": 0, "restricted": 0, "unavailable": 0}

    for row in med_rows:
        nom = row["nom"]
        substance = row["substance"]
        statut = row["statut"]
        forme = "" if row["forme"] == "-" else row["forme"]
        cat = classify_status_code(statut)

        if statut not in status_to_idx:
            status_to_idx[statut] = len(status_list)
            status_list.append(statut)
            status_cats.append(cat)
        st_idx = status_to_idx[statut]

        if forme not in forme_to_idx:
            forme_to_idx[forme] = len(forme_list)
            forme_list.append(forme)
        fm_idx = forme_to_idx[forme]

        dci_key = canonical_dci_key(substance)
        group_key = (normalize_text(nom), dci_key or normalize_text(substance))

        if group_key not in groups_map:
            fam = classify_family(substance)
            fam_idx = -1
            if fam:
                if fam not in family_to_idx:
                    family_to_idx[fam] = len(family_list)
                    family_list.append(fam)
                fam_idx = family_to_idx[fam]

            groups_map[group_key] = {
                "n": nom,
                "s": substance,
                "k": dci_key,
                "f": fam_idx,
                "a": 0,
                "r": 0,
                "u": 0,
                "i": [],
            }

        grp = groups_map[group_key]
        grp[cat] += 1
        grp["i"].append([
            "" if row["dosage"] == "-" else row["dosage"],
            "" if row["presentation"] == "-" else row["presentation"],
            fm_idx,
            st_idx,
        ])

        totals["total"] += 1
        if cat == "a":
            totals["available"] += 1
        elif cat == "r":
            totals["restricted"] += 1
        else:
            totals["unavailable"] += 1

    cat_order = {"a": 0, "r": 1, "u": 2}
    for grp in groups_map.values():
        grp["i"].sort(key=lambda item: (cat_order[status_cats[item[3]]], item[0], forme_list[item[2]], item[1]))

    # Exporte uniquement les alias de marques étrangères dont la molécule existe dans la base
    existing_dci_keys = {g["k"] for g in groups_map.values() if g["k"]}
    compact_aliases: dict[str, dict[str, str]] = {}
    for alias_key, info in FOREIGN_BRAND_ALIASES.items():
        dci_k = canonical_dci_key(info["dci"])
        if dci_k in existing_dci_keys:
            compact_aliases[alias_key] = {
                "l": info["label"],
                "d": info["dci"],
                "k": dci_k,
            }

    classified_brands = sum(1 for g in groups_map.values() if g["f"] >= 0)
    classified_avail = sum(1 for g in groups_map.values() if g["a"] > 0 and g["f"] >= 0)
    total_avail_brands = sum(1 for g in groups_map.values() if g["a"] > 0)

    payload = {
        "v": 3,
        "statuses": status_list,
        "statusCats": status_cats,
        "formes": forme_list,
        "families": family_list,
        "aliases": compact_aliases,
        "groups": list(groups_map.values()),
    }
    totals["brands"] = len(groups_map)
    totals["families"] = len(family_list)
    totals["classified_brands"] = classified_brands
    totals["classified_avail_brands"] = classified_avail
    totals["total_avail_brands"] = total_avail_brands
    totals["aliases"] = len(compact_aliases)
    return payload, totals


def compute_content_hash(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in paths:
        if p.exists():
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()[:10]


def update_sw_cache_version(sw_path: Path, build_hash: str) -> None:
    content = sw_path.read_text(encoding="utf-8")
    new_line = f'const CACHE_NAME = "pharmacie-para-{build_hash}";'
    updated, count = re.subn(r'const CACHE_NAME = "[^"]+";', new_line, content, count=1)
    if count != 1:
        raise RuntimeError("Impossible de mettre à jour CACHE_NAME dans sw.js")
    if updated != content:
        sw_path.write_text(updated, encoding="utf-8")


def main() -> None:
    med_rows = read_and_validate_csv(
        APP_DIR / "medicaments.csv",
        ["nom", "dosage", "substance", "presentation", "forme", "statut"],
    )
    alim_rows = read_and_validate_csv(
        APP_DIR / "aliments.csv",
        ["aliment", "agit_comme", "substance_liee", "composants", "effet", "niveau_preuve", "precaution", "source"],
        unique_col="aliment",
    )
    symp_rows = read_and_validate_csv(
        APP_DIR / "symptomes.csv",
        ["symptome", "causes_possibles", "conseils", "urgence", "pathologies_associees", "source"],
        unique_col="symptome",
    )

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    grouped_payload, med_stats = build_grouped_medicaments(med_rows)

    med_json_path = DATA_DIR / "medicaments.min.json"
    med_json_bytes = json.dumps(grouped_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    med_json_path.write_bytes(med_json_bytes)

    build_hash = compute_content_hash([
        APP_DIR / "index.html",
        APP_DIR / "style.css",
        APP_DIR / "app.js",
        APP_DIR / "manifest.json",
        med_json_path,
        APP_DIR / "aliments.csv",
        APP_DIR / "symptomes.csv",
    ])

    meta = {
        "version": build_hash,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "counts": {
            "medicaments": med_stats["total"],
            "brands": med_stats["brands"],
            "families": med_stats["families"],
            "aliases": med_stats["aliases"],
            "available": med_stats["available"],
            "restricted": med_stats["restricted"],
            "unavailable": med_stats["unavailable"],
            "aliments": len(alim_rows),
            "symptomes": len(symp_rows),
        },
    }
    (DATA_DIR / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    csv_size = (APP_DIR / "medicaments.csv").stat().st_size
    json_size = med_json_path.stat().st_size
    cov_all = med_stats["classified_brands"] / med_stats["brands"] * 100
    cov_avail = med_stats["classified_avail_brands"] / max(1, med_stats["total_avail_brands"]) * 100

    print(
        f"Validation OK : {med_stats['total']} présentations ({med_stats['brands']} spécialités), "
        f"{len(alim_rows)} aliments, {len(symp_rows)} symptômes."
    )
    print(
        f"Familles ATC  : {med_stats['families']} familles | "
        f"couverture {cov_all:.1f}% (total) / {cov_avail:.1f}% (commercialisés) | "
        f"{med_stats['aliases']} alias marques (ex. Dafalgan -> Paracétamol)"
    )
    print(f"Optimisation  : medicaments.csv ({csv_size / 1024:.0f} Ko) -> data/medicaments.min.json ({json_size / 1024:.0f} Ko)")
    print(f"Build hash    : {build_hash}")

    if (APP_DIR / "sw.js").exists():
        update_sw_cache_version(APP_DIR / "sw.js", build_hash)
        print(f"Service Worker: CACHE_NAME mis à jour -> pharmacie-para-{build_hash}")


if __name__ == "__main__":
    main()
