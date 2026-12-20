#!/usr/bin/env python3
"""
Collecteur rapide et résilient pour la base officielle AMMPS Maroc.
"""

from __future__ import annotations

import argparse
import csv
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter

BASE_URL = "https://www.ammps.gov.ma/recherche-medicaments"
DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "medicaments.csv"
FIELDNAMES = ["nom", "dosage", "substance", "presentation", "forme", "statut"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9",
}

_thread_local = threading.local()


def get_session() -> requests.Session:
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update(HEADERS)
        _thread_local.session = session
    return session


def extract_text(card, selector: str) -> str:
    el = card.select_one(selector)
    if not el:
        return ""
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def parse_cards(soup: BeautifulSoup) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for card in soup.select(".medicament-card"):
        results.append({
            "nom": extract_text(card, ".medicament-title"),
            "dosage": extract_text(card, ".medicament-mini-line").replace("Dosage :", "").strip(),
            "substance": extract_text(card, ".medicament-substance").replace("Substance active :", "").strip(),
            "presentation": extract_text(card, ".medicament-presentation").replace("Présentation :", "").strip(),
            "forme": extract_text(card, ".medicament-forme"),
            "statut": extract_text(card, ".status-pill"),
        })
    return results


def detect_total_pages(soup: BeautifulSoup) -> int | None:
    max_page = 0
    for link in soup.select("a[href*='page=']"):
        href = link.get("href") or ""
        m = re.search(r"[?&]page=(\d+)", href)
        if m:
            max_page = max(max_page, int(m.group(1)))
    return max_page if max_page > 1 else None


def fetch_page(page: int, max_retries: int = 4, delay: float = 0.15) -> tuple[int, list[dict[str, str]], BeautifulSoup | None]:
    session = get_session()
    for attempt in range(1, max_retries + 1):
        try:
            if delay > 0 and page > 1:
                time.sleep(delay)
            resp = session.get(BASE_URL, params={"page": page}, timeout=25)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            return page, parse_cards(soup), soup if page == 1 else None
        except requests.RequestException as exc:
            wait = min(20, (2 ** attempt) + 0.5)
            if attempt < max_retries:
                print(f"  [Page {page}] tentative {attempt}/{max_retries} échouée ({exc}) -> retry dans {wait:.1f}s")
                time.sleep(wait)
            else:
                raise RuntimeError(f"Échec définitif page {page} : {exc}") from exc
    return page, [], None


def save_csv(records: list[dict[str, str]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(".csv.tmp")
    with tmp_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(records)
    tmp_path.replace(output_path)


def collect_all(workers: int, max_pages: int, delay: float) -> list[dict[str, str]]:
    start = time.monotonic()
    print(f"Connexion à {BASE_URL} (workers={workers})...")

    _, page1_items, soup1 = fetch_page(1, delay=0)
    if not page1_items:
        raise RuntimeError("Aucun médicament trouvé sur la page 1.")

    detected_total = detect_total_pages(soup1) if soup1 is not None else None
    target_total = min(max_pages, detected_total) if (max_pages > 0 and detected_total) else (max_pages or detected_total)

    results_by_page: dict[int, list[dict[str, str]]] = {1: page1_items}
    failed_pages: list[int] = []

    if target_total:
        print(f"Page 1 OK ({len(page1_items)} items). Total détecté : {target_total} pages.")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(fetch_page, p, 4, delay): p for p in range(2, target_total + 1)}
            done_count = 1
            for future in as_completed(futures):
                p = futures[future]
                try:
                    page_num, items, _ = future.result()
                    if items:
                        results_by_page[page_num] = items
                except Exception as exc:
                    print(f"  [ERREUR] {exc}")
                    failed_pages.append(p)
                done_count += 1
                if done_count % 50 == 0 or done_count == target_total:
                    elapsed = time.monotonic() - start
                    total_so_far = sum(len(v) for v in results_by_page.values())
                    print(f"Progression : {done_count}/{target_total} pages ({total_so_far} médicaments, {elapsed:.1f}s)")
    else:
        print(f"Page 1 OK ({len(page1_items)} items). Mode pagination dynamique...")
        next_page = 2
        batch_size = max(workers * 2, 10)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while True:
                batch = list(range(next_page, next_page + batch_size))
                futures = {pool.submit(fetch_page, p, 4, delay): p for p in batch}
                empty_seen = False
                for future in as_completed(futures):
                    p = futures[future]
                    try:
                        page_num, items, _ = future.result()
                        if items:
                            results_by_page[page_num] = items
                        else:
                            empty_seen = True
                    except Exception as exc:
                        print(f"  [ERREUR] {exc}")
                        failed_pages.append(p)
                if empty_seen:
                    break
                next_page += batch_size

    if failed_pages:
        for p in sorted(failed_pages):
            try:
                _, items, _ = fetch_page(p, max_retries=3, delay=0.5)
                if items:
                    results_by_page[p] = items
            except Exception as exc:
                print(f"  [IGNORE] page {p} inaccessible : {exc}")

    ordered: list[dict[str, str]] = []
    for p in sorted(results_by_page.keys()):
        ordered.extend(results_by_page[p])

    print(f"Collecte terminée : {len(ordered)} médicaments sur {len(results_by_page)} pages en {time.monotonic() - start:.1f}s.")
    return ordered


def main() -> int:
    parser = argparse.ArgumentParser(description="Collecteur rapide AMMPS Maroc")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--delay", type=float, default=0.15)
    parser.add_argument("--max-pages", type=int, default=0)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    records = collect_all(workers=max(1, args.workers), max_pages=args.max_pages, delay=max(0.0, args.delay))

    if args.dry_run:
        return 0

    if args.max_pages == 0 and len(records) < 1000:
        raise RuntimeError(f"Sécurité : seulement {len(records)} médicaments récupérés (< 1000).")

    save_csv(records, args.output)
    print(f"Sauvegardé dans {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
