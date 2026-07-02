"""
Scrapes the SHL Product Catalog, restricted to Individual Test Solutions (type=1).

Two-phase scrape:
  1. Walk the paginated catalog listing (start=0,12,24,...) collecting
     name + detail URL + the inline badges shown in the listing table
     (test type letters, remote testing, adaptive/IRT).
  2. Visit each detail page to pull the richer fields the listing doesn't
     show: description, job levels, languages, approximate completion time.

Run:
    python scrape_catalog.py --out ../data/catalog.json

Notes:
- SHL's markup shifts occasionally (they redesign the catalog table every
  year or two). The parsing below targets the structure as of mid-2026:
  a table with rows containing an anchor to /solutions/products/product-catalog/view/...
  and a set of small circular badges for K/P/A/B/S/E/D/C test types and a
  green dot for "Remote Testing = Yes" / another for "Adaptive/IRT = Yes".
  If SHL changes the DOM, fix the CSS selectors in `parse_listing_page`
  and `parse_detail_page` — the rest of the pipeline doesn't care.
- Be a polite scraper: sleep between requests, identify yourself, cache
  pages to disk so re-runs don't hit the site again.
"""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://www.shl.com"
CATALOG_URL = "https://www.shl.com/solutions/products/product-catalog/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SHL-Assignment-Bot/1.0; educational take-home assignment)"
}
CACHE_DIR = Path(__file__).parent / ".page_cache"
CACHE_DIR.mkdir(exist_ok=True)

TEST_TYPE_LEGEND = {
    "A": "Ability & Aptitude",
    "B": "Biodata & Situational Judgement",
    "C": "Competencies",
    "D": "Development & 360",
    "E": "Assessment Exercises",
    "K": "Knowledge & Skills",
    "P": "Personality & Behavior",
    "S": "Simulations",
}


def get(url: str, params: dict | None = None) -> str:
    """GET with a tiny disk cache so re-running the scraper is cheap."""
    cache_key = re.sub(r"[^a-zA-Z0-9]+", "_", url + json.dumps(params or {}))[:180]
    cache_file = CACHE_DIR / f"{cache_key}.html"
    if cache_file.exists():
        return cache_file.read_text(encoding="utf-8")
    resp = requests.get(url, params=params, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    cache_file.write_text(resp.text, encoding="utf-8")
    time.sleep(0.6)  # be polite
    return resp.text


def parse_listing_page(html: str) -> list[dict]:
    """Extract rows from one page of the catalog table."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    # Every catalog row is an <a> pointing at a product detail view page.
    for a in soup.select('a[href*="/product-catalog/view/"]'):
        name = a.get_text(strip=True)
        href = a.get("href")
        if not name or not href:
            continue
        url = urljoin(BASE, href)

        # The row (table row / list item) surrounding the link usually
        # carries the badge info as sibling elements or a data attribute.
        row_el = a.find_parent("tr") or a.find_parent("li") or a.parent

        remote_testing = False
        adaptive_irt = False
        test_types: list[str] = []

        if row_el is not None:
            row_text = row_el.get_text(" ", strip=True)
            if "Remote Testing" in row_text or row_el.select_one(".catalogue__circle.-yes, .green-dot"):
                remote_testing = True
            if "Adaptive" in row_text or "IRT" in row_text:
                adaptive_irt = True
            # Single-letter badges (K/P/A/B/S/E/D/C)
            for badge in row_el.select("span.product-catalogue__key, span.test-type-badge"):
                t = badge.get_text(strip=True)
                if t in TEST_TYPE_LEGEND:
                    test_types.append(t)

        rows.append(
            {
                "name": name,
                "url": url,
                "remote_testing": remote_testing,
                "adaptive_irt": adaptive_irt,
                "test_types": sorted(set(test_types)),
            }
        )
    return rows


def parse_detail_page(html: str) -> dict:
    """Pull description / job levels / languages / duration / test types
    from a single product detail page."""
    soup = BeautifulSoup(html, "html.parser")

    # Main descriptive paragraph is typically the first substantial <p>
    # in the main content area.
    description = ""
    main = soup.select_one("main") or soup
    for p in main.select("p"):
        txt = p.get_text(" ", strip=True)
        if len(txt) > 60:
            description = txt
            break

    full_text = main.get_text(" ", strip=True)

    # Test Type letters appear as "Test Type: A B P" in the fact sheet block.
    test_types = []
    m = re.search(r"Test Type:?\s*([A-Z](?:\s+[A-Z])*)", full_text)
    if m:
        test_types = [c for c in m.group(1).split() if c in TEST_TYPE_LEGEND]

    remote_testing = "Remote Testing" in full_text
    adaptive_irt = bool(re.search(r"Adaptive\s*/?\s*IRT", full_text, re.I))

    duration = None
    m = re.search(r"Approximate Completion Time in minutes\s*=?\s*(\d+)", full_text)
    if m:
        duration = int(m.group(1))

    # Job levels / languages are usually a comma-joined list right after
    # the description, ending before "Test Type:" or "Approximate...".
    job_levels: list[str] = []
    languages: list[str] = []
    known_levels = [
        "Entry-Level", "Graduate", "Manager", "Mid-Professional",
        "Professional Individual Contributor", "Supervisor", "Director",
        "Executive", "General Population",
    ]
    for lvl in known_levels:
        if lvl in full_text:
            job_levels.append(lvl)

    return {
        "description": description,
        "test_types": sorted(set(test_types)),
        "remote_testing": remote_testing,
        "adaptive_irt": adaptive_irt,
        "duration_minutes": duration,
        "job_levels": job_levels,
    }


def scrape_all(max_pages: int = 60, page_size: int = 12) -> list[dict]:
    """Walk the paginated Individual Test Solutions listing (type=1)."""
    all_rows: dict[str, dict] = {}
    for page_idx in range(max_pages):
        start = page_idx * page_size
        html = get(
            CATALOG_URL,
            params={"type": 1, "start": start},
        )
        rows = parse_listing_page(html)
        if not rows:
            break
        new_count = 0
        for r in rows:
            if r["url"] not in all_rows:
                all_rows[r["url"]] = r
                new_count += 1
        print(f"page start={start}: {len(rows)} rows ({new_count} new)")
        if new_count == 0:
            # Hit the end of pagination (SHL just re-serves the last page)
            break

    catalog = list(all_rows.values())

    # Enrich each entry with the detail page
    for i, entry in enumerate(catalog):
        try:
            detail_html = get(entry["url"])
            details = parse_detail_page(detail_html)
            # Prefer detail-page test types (more reliable) but fall back
            # to whatever the listing page gave us.
            entry["test_types"] = details["test_types"] or entry["test_types"]
            entry["remote_testing"] = details["remote_testing"] or entry["remote_testing"]
            entry["adaptive_irt"] = details["adaptive_irt"] or entry["adaptive_irt"]
            entry["description"] = details["description"]
            entry["duration_minutes"] = details["duration_minutes"]
            entry["job_levels"] = details["job_levels"]
        except Exception as e:
            print(f"  ! failed detail fetch for {entry['url']}: {e}")
        if (i + 1) % 25 == 0:
            print(f"  enriched {i + 1}/{len(catalog)}")

    return catalog


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../data/catalog.json")
    ap.add_argument("--max-pages", type=int, default=60)
    args = ap.parse_args()

    catalog = scrape_all(max_pages=args.max_pages)
    print(f"\nTotal Individual Test Solutions scraped: {len(catalog)}")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    print(f"Wrote {out_path.resolve()}")


if __name__ == "__main__":
    main()
