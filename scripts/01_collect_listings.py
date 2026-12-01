"""Collect raw real estate listings from ToS-compliant Kathmandu portals.

Sources (all audited in docs/source_log.md on 2026-12-01):
  1. nepalpropertybazaar.com (WP REST API: Kathmandu Land, House, Commercial)
  2. rshousing.com.np (paginated /properties + detail pages)
  3. gharjagganepal.com (gd_place-sitemap.xml Kathmandu URLs)
  4. 1ropani.com (sitemap.xml English /listings/ URLs)

Saves timestamped append-only JSONL files under data/raw/listings/.
Never overwrites existing raw files from the same day unless --force is passed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "listings"

USER_AGENT = "KMC-LVT-AcademicResearch/1.0 (+https://github.com/SydAt1/LVT_Simulation_Kathmandui)"
DELAY_SEC = 0.55
TIMEOUT_SEC = 20


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})
    return s


def get_with_retry(
    session: requests.Session, url: str, params: dict | None = None, max_retries: int = 3
) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            resp = session.get(url, params=params, timeout=TIMEOUT_SEC)
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (2**attempt))
                continue
            resp.raise_for_status()
            return resp
        except Exception as exc:
            last_exc = exc
            time.sleep(1.0 * (2**attempt))
    raise RuntimeError(f"Failed GET {url}: {last_exc}")


def write_jsonl(path: Path, records: list[dict[str, Any]], force: bool = False) -> Path:
    if path.exists() and not force:
        ts = datetime.now(timezone.utc).strftime("%H%M%S")
        path = path.with_name(f"{path.stem}_{ts}{path.suffix}")
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return path


def fetch_wp_taxonomy(session: requests.Session, base_url: str, tax: str) -> dict[int, dict]:
    mapping: dict[int, dict] = {}
    page = 1
    while True:
        url = f"{base_url}/wp-json/wp/v2/{tax}"
        resp = get_with_retry(session, url, params={"per_page": 100, "page": page})
        items = resp.json()
        if not items:
            break
        for it in items:
            mapping[int(it["id"])] = {
                "id": it["id"],
                "name": it.get("name"),
                "slug": it.get("slug"),
                "count": it.get("count"),
            }
        total_pages = int(resp.headers.get("X-WP-TotalPages", "1"))
        if page >= total_pages:
            break
        page += 1
        time.sleep(0.3)
    return mapping


def collect_npb(session: requests.Session, date_tag: str, force: bool) -> dict[str, Any]:
    base = "https://nepalpropertybazaar.com"
    print("[1/4] Collecting Nepal Property Bazaar (WP REST API)...")
    tax_maps = {
        tax: fetch_wp_taxonomy(session, base, tax)
        for tax in ("property_type", "property_status", "property_city", "property_area")
    }

    records: list[dict[str, Any]] = []
    # property_city=81 (Kathmandu), property_type=63 (Land), 57 (House), 105 (Commercial)
    page = 1
    total_pages = 1
    while page <= total_pages:
        resp = get_with_retry(
            session,
            f"{base}/wp-json/wp/v2/properties",
            params={
                "property_city": 81,
                "property_type": "63,57,105",
                "per_page": 100,
                "page": page,
            },
        )
        total_pages = int(resp.headers.get("X-WP-TotalPages", "1"))
        items = resp.json()
        scrape_ts = utc_now_iso()
        for it in items:
            records.append(
                {
                    "source_site": "nepalpropertybazaar",
                    "source_listing_id": str(it.get("id")),
                    "source_url": it.get("link"),
                    "scrape_date": scrape_ts,
                    "resolved_taxonomies": {
                        "property_type": [
                            tax_maps["property_type"].get(tid, {"id": tid})
                            for tid in it.get("property_type", [])
                        ],
                        "property_status": [
                            tax_maps["property_status"].get(sid, {"id": sid})
                            for sid in it.get("property_status", [])
                        ],
                        "property_city": [
                            tax_maps["property_city"].get(cid, {"id": cid})
                            for cid in it.get("property_city", [])
                        ],
                        "property_area": [
                            tax_maps["property_area"].get(aid, {"id": aid})
                            for aid in it.get("property_area", [])
                        ],
                    },
                    "raw": it,
                }
            )
        print(f"  NPB page {page}/{total_pages}: {len(items)} items")
        page += 1
        time.sleep(DELAY_SEC)

    out_path = write_jsonl(RAW_DIR / f"npb_kathmandu_raw_{date_tag}.jsonl", records, force=force)
    return {"source": "nepalpropertybazaar", "count": len(records), "file": str(out_path)}


def extract_coords_from_html(html: str) -> tuple[float | None, float | None]:
    # Reject known GeoDirectory default fallback (Chitwan) or zero coordinates
    def _valid(lat: float, lon: float) -> bool:
        if abs(lat - 27.6169838) < 1e-5 and abs(lon - 84.5661014) < 1e-5:
            return False
        return 26.0 <= lat <= 30.5 and 80.0 <= lon <= 88.5

    # Prioritize explicit GeoCoordinates JSON-LD and data-lat/data-lng attributes
    patterns = [
        r'"@type"\s*:\s*"GeoCoordinates"\s*,\s*"latitude"\s*:\s*"?([0-9]+\.[0-9]+)"?\s*,\s*"longitude"\s*:\s*"?([0-9]+\.[0-9]+)"?',
        r'data-lat=["\']([0-9]+\.[0-9]+)["\']\s+data-lng=["\']([0-9]+\.[0-9]+)["\']',
        r'"lat"\s*:\s*([0-9]+\.[0-9]+)\s*,\s*"lng"\s*:\s*([0-9]+\.[0-9]+)',
        r'"latitude"\s*:\s*"?([0-9]+\.[0-9]+)"?\s*,\s*"longitude"\s*:\s*"?([0-9]+\.[0-9]+)"?',
        r'@([2][7]\.[0-9]+),([8][5]\.[0-9]+)',
        r'[?&]q=([2][7]\.[0-9]+),([8][5]\.[0-9]+)',
    ]
    for pat in patterns:
        for m in re.finditer(pat, html, flags=re.IGNORECASE | re.DOTALL):
            try:
                lat, lon = float(m.group(1)), float(m.group(2))
                if _valid(lat, lon):
                    return lat, lon
            except ValueError:
                pass
    return None, None


def collect_rshousing(session: requests.Session, date_tag: str, force: bool) -> dict[str, Any]:
    base = "https://rshousing.com.np"
    print("[2/4] Collecting RS Housing (/properties)...")
    seen_urls: list[str] = []
    seen_set: set[str] = set()
    page = 1
    while page <= 60:
        resp = get_with_retry(session, f"{base}/properties", params={"page": page})
        links = re.findall(r'href="(https?://rshousing\.com\.np/property/[^"]+)"', resp.text)
        new_links = [u for u in dict.fromkeys(links) if u not in seen_set]
        if not new_links:
            print(f"  RS Housing stopped at page {page} (0 new links).")
            break
        for u in new_links:
            seen_set.add(u)
            seen_urls.append(u)
        print(f"  RS Housing list page {page}: +{len(new_links)} (total {len(seen_urls)})")
        page += 1
        time.sleep(DELAY_SEC)

    records: list[dict[str, Any]] = []
    errors = 0
    for idx, url in enumerate(seen_urls, 1):
        try:
            resp = get_with_retry(session, url)
            html = resp.text
            soup = BeautifulSoup(html, "lxml")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            clean_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
            h1_el = soup.find("h1")
            title_el = soup.find("title")
            lat, lon = extract_coords_from_html(html)
            slug = urlparse(url).path.rstrip("/").split("/")[-1]
            m_id = re.search(r"(RS\d+)$", slug, flags=re.IGNORECASE)
            records.append(
                {
                    "source_site": "rshousing",
                    "source_listing_id": m_id.group(1).upper() if m_id else slug,
                    "source_url": url,
                    "scrape_date": utc_now_iso(),
                    "title": title_el.get_text(strip=True) if title_el else None,
                    "h1": h1_el.get_text(" ", strip=True) if h1_el else None,
                    "lat": lat,
                    "lon": lon,
                    "text": clean_text,
                }
            )
        except Exception as exc:
            errors += 1
            print(f"  WARN RS Housing error on {url}: {exc}")
        if idx % 25 == 0 or idx == len(seen_urls):
            print(f"  RS Housing detail {idx}/{len(seen_urls)} (errors={errors})")
        time.sleep(DELAY_SEC)

    out_path = write_jsonl(RAW_DIR / f"rshousing_raw_{date_tag}.jsonl", records, force=force)
    return {
        "source": "rshousing",
        "count": len(records),
        "errors": errors,
        "file": str(out_path),
    }


def collect_gharjagganepal(session: requests.Session, date_tag: str, force: bool) -> dict[str, Any]:
    sm_url = "https://gharjagganepal.com/gd_place-sitemap.xml"
    print("[3/4] Collecting Ghar Jagga Nepal (gd_place-sitemap.xml)...")
    resp = get_with_retry(session, sm_url)
    all_urls = re.findall(r"<loc>([^<]+)</loc>", resp.text)
    prop_urls = [u for u in all_urls if "/properties/" in u]
    ktm_urls = [u for u in prop_urls if "kathmandu" in u.lower()]
    print(f"  Sitemap total={len(all_urls)}, property URLs={len(prop_urls)}, kathmandu URLs={len(ktm_urls)}")

    records: list[dict[str, Any]] = []
    errors = 0
    for idx, url in enumerate(ktm_urls, 1):
        try:
            r = get_with_retry(session, url)
            html = r.text
            soup = BeautifulSoup(html, "lxml")
            ld_blocks = []
            for sc in soup.find_all("script", attrs={"type": "application/ld+json"}):
                if sc.string:
                    ld_blocks.append(sc.string.strip())
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            clean_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
            h1_el = soup.find("h1")
            title_el = soup.find("title")
            lat, lon = extract_coords_from_html(html)
            slug = urlparse(url).path.rstrip("/").split("/")[-1]
            records.append(
                {
                    "source_site": "gharjagganepal",
                    "source_listing_id": slug,
                    "source_url": url,
                    "scrape_date": utc_now_iso(),
                    "title": title_el.get_text(strip=True) if title_el else None,
                    "h1": h1_el.get_text(" ", strip=True) if h1_el else None,
                    "lat": lat,
                    "lon": lon,
                    "ld_json": ld_blocks,
                    "text": clean_text,
                }
            )
        except Exception as exc:
            errors += 1
            print(f"  WARN GharJaggaNepal error on {url}: {exc}")
        if idx % 20 == 0 or idx == len(ktm_urls):
            print(f"  GharJaggaNepal detail {idx}/{len(ktm_urls)} (errors={errors})")
        time.sleep(DELAY_SEC)

    out_path = write_jsonl(RAW_DIR / f"gharjagganepal_raw_{date_tag}.jsonl", records, force=force)
    return {
        "source": "gharjagganepal",
        "sitemap_total": len(prop_urls),
        "kathmandu_urls": len(ktm_urls),
        "count": len(records),
        "errors": errors,
        "file": str(out_path),
    }


def collect_1ropani(session: requests.Session, date_tag: str, force: bool) -> dict[str, Any]:
    sm_url = "https://1ropani.com/sitemap.xml"
    print("[4/4] Collecting One Ropani (sitemap.xml)...")
    resp = get_with_retry(session, sm_url)
    all_urls = re.findall(r"<loc>([^<]+)</loc>", resp.text)
    en_listings = [u for u in all_urls if re.match(r"^https://1ropani\.com/listings/[^/]+$", u)]
    print(f"  1ropani English /listings/ URLs={len(en_listings)}")

    records: list[dict[str, Any]] = []
    errors = 0
    for idx, url in enumerate(en_listings, 1):
        try:
            r = get_with_retry(session, url)
            html = r.text
            soup = BeautifulSoup(html, "lxml")
            ld_blocks = []
            for sc in soup.find_all("script", attrs={"type": "application/ld+json"}):
                if sc.string:
                    try:
                        ld_blocks.append(json.loads(sc.string))
                    except Exception:
                        ld_blocks.append(sc.string.strip())
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            clean_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
            h1_el = soup.find("h1")
            title_el = soup.find("title")
            lat, lon = extract_coords_from_html(html)
            slug = urlparse(url).path.rstrip("/").split("/")[-1]
            records.append(
                {
                    "source_site": "1ropani",
                    "source_listing_id": slug,
                    "source_url": url,
                    "scrape_date": utc_now_iso(),
                    "title": title_el.get_text(strip=True) if title_el else None,
                    "h1": h1_el.get_text(" ", strip=True) if h1_el else None,
                    "lat": lat,
                    "lon": lon,
                    "ld_json": ld_blocks,
                    "text": clean_text,
                }
            )
        except Exception as exc:
            errors += 1
            print(f"  WARN 1ropani error on {url}: {exc}")
        time.sleep(DELAY_SEC)

    out_path = write_jsonl(RAW_DIR / f"1ropani_raw_{date_tag}.jsonl", records, force=force)
    return {"source": "1ropani", "count": len(records), "errors": errors, "file": str(out_path)}


def collect_indus(session: requests.Session, date_tag: str, force: bool) -> dict[str, Any]:
    base = "https://induspropertynepal.com"
    print("[5/6] Collecting Indus Property Nepal (WP REST API)...")
    tax_maps = {
        tax: fetch_wp_taxonomy(session, base, tax)
        for tax in ("property_type", "property_status", "property_city", "property_area")
    }

    records: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    # property_city=29 (Kathmandu) and 299 (Dhumbarahi)
    for city_id in (29, 299):
        page = 1
        total_pages = 1
        while page <= total_pages:
            resp = get_with_retry(
                session,
                f"{base}/wp-json/wp/v2/properties",
                params={"property_city": city_id, "per_page": 100, "page": page},
            )
            total_pages = int(resp.headers.get("X-WP-TotalPages", "1"))
            items = resp.json()
            scrape_ts = utc_now_iso()
            for it in items:
                iid = int(it["id"])
                if iid in seen_ids:
                    continue
                seen_ids.add(iid)
                records.append(
                    {
                        "source_site": "induspropertynepal",
                        "source_listing_id": str(iid),
                        "source_url": it.get("link"),
                        "scrape_date": scrape_ts,
                        "resolved_taxonomies": {
                            "property_type": [
                                tax_maps["property_type"].get(tid, {"id": tid})
                                for tid in it.get("property_type", [])
                            ],
                            "property_status": [
                                tax_maps["property_status"].get(sid, {"id": sid})
                                for sid in it.get("property_status", [])
                            ],
                            "property_city": [
                                tax_maps["property_city"].get(cid, {"id": cid})
                                for cid in it.get("property_city", [])
                            ],
                            "property_area": [
                                tax_maps["property_area"].get(aid, {"id": aid})
                                for aid in it.get("property_area", [])
                            ],
                        },
                        "raw": it,
                    }
                )
            print(f"  Indus city={city_id} page {page}/{total_pages}: {len(items)} items")
            page += 1
            time.sleep(DELAY_SEC)

    out_path = write_jsonl(RAW_DIR / f"indus_kathmandu_raw_{date_tag}.jsonl", records, force=force)
    return {"source": "induspropertynepal", "count": len(records), "file": str(out_path)}


def collect_sorealestate(session: requests.Session, date_tag: str, force: bool) -> dict[str, Any]:
    base = "https://sorealestate.com.np"
    print("[6/6] Collecting SO Real Estate (WP REST API)...")
    records: list[dict[str, Any]] = []
    page = 1
    total_pages = 1
    while page <= total_pages:
        resp = get_with_retry(
            session,
            f"{base}/wp-json/wp/v2/property",
            params={"per_page": 100, "page": page},
        )
        total_pages = int(resp.headers.get("X-WP-TotalPages", "1"))
        items = resp.json()
        scrape_ts = utc_now_iso()
        for it in items:
            records.append(
                {
                    "source_site": "sorealestate",
                    "source_listing_id": str(it.get("id")),
                    "source_url": it.get("link"),
                    "scrape_date": scrape_ts,
                    "raw": it,
                }
            )
        print(f"  SO Real Estate page {page}/{total_pages}: {len(items)} items")
        page += 1
        time.sleep(DELAY_SEC)

    out_path = write_jsonl(RAW_DIR / f"sorealestate_raw_{date_tag}.jsonl", records, force=force)
    return {"source": "sorealestate", "count": len(records), "file": str(out_path)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect raw listings from ToS-compliant portals.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing same-day raw files.")
    parser.add_argument(
        "--sources",
        default="npb,rshousing,gharjagganepal,1ropani,indus,sorealestate",
        help="Comma-separated sources to run (default: all 6).",
    )
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    session = make_session()
    selected = {s.strip().lower() for s in args.sources.split(",") if s.strip()}

    collectors = [
        ("npb", collect_npb),
        ("rshousing", collect_rshousing),
        ("gharjagganepal", collect_gharjagganepal),
        ("1ropani", collect_1ropani),
        ("indus", collect_indus),
        ("sorealestate", collect_sorealestate),
    ]

    results = []
    for name, fn in collectors:
        if name not in selected:
            continue
        try:
            results.append(fn(session, date_tag, args.force))
        except Exception as exc:
            print(f"ERROR collecting {name}: {exc}")
            results.append({"source": name, "count": 0, "error": str(exc), "file": None})

    manifest = {
        "run_utc": utc_now_iso(),
        "sources": results,
    }
    ts_tag = datetime.now(timezone.utc).strftime("%H%M%S")
    manifest_path = RAW_DIR / f"collection_manifest_{date_tag}_{ts_tag}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Collection summary:", json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
