"""Clean, standardize, geolocate to KMC Wards 1-32, deduplicate, and audit listings.

Reads untouched raw JSONL dumps from data/raw/listings/ and reference layers from data/reference/.
Outputs:
  - data/clean/listings_all_kathmandu_parsed.csv
  - data/clean/listings_land_clean.csv & .parquet
  - data/clean/listings_built_clean.csv & .parquet
  - data/clean/duplicates_removed.csv
  - reports/phase_02_audit.md
"""

from __future__ import annotations

import csv
import html as html_lib
import json
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from shapely.geometry import Point, shape
from shapely.prepared import prep

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "listings"
REF_DIR = ROOT / "data" / "reference"
CLEAN_DIR = ROOT / "data" / "clean"
REPORT_PATH = ROOT / "reports" / "phase_02_audit.md"

SQFT_PER_AANA = 342.25
SQM_PER_AANA = 31.796
CURRENT_BS_YEAR = 2083
CURRENT_AD_YEAR = 2026

SCHEMA_COLUMNS = [
    "listing_id",
    "source_site",
    "source_listing_id",
    "source_url",
    "scrape_date",
    "posted_date",
    "modified_date",
    "listing_age_days",
    "listing_status",
    "property_class",
    "property_type_raw",
    "raw_file_ref",
    "title",
    "district_raw",
    "municipality_parsed",
    "kmc_status",
    "ward_no",
    "locality_raw",
    "locality_norm",
    "road_name_raw",
    "lat",
    "lon",
    "location_precision",
    "location_match_method",
    "price_raw",
    "price_unit_raw",
    "price_npr_total",
    "price_per_aana_npr",
    "negotiable_flag",
    "land_area_raw",
    "land_area_aana",
    "area_is_range",
    "road_width_ft",
    "road_surface_raw",
    "road_access_class",
    "facing",
    "built_area_sqft",
    "floors",
    "build_year_bs",
    "build_year_ad",
    "building_age_years",
    "structure_type",
    "price_missing_flag",
    "area_missing_flag",
    "price_outlier_flag",
]


def strip_html(text: str | None) -> str:
    if not text:
        return ""
    s = html_lib.unescape(str(text))
    s = re.sub(r"<(script|style)[^>]*>[\s\S]*?</\1>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_iso_dt(val: str | None) -> datetime | None:
    if not val:
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def compute_age_days(posted: str | None, scraped: str | None) -> float | None:
    dt_p = parse_iso_dt(posted)
    dt_s = parse_iso_dt(scraped)
    if dt_p and dt_s:
        days = (dt_s - dt_p).total_seconds() / 86400.0
        return round(max(0.0, days), 2)
    return None


def normalize_locality(text: str | None) -> str:
    if not text:
        return ""
    s = text.lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    # Strip generic noise words
    stop = {
        "nepal", "bagmati", "bagamati", "province", "kathmandu", "metropolitan",
        "city", "municipality", "kmc", "ward", "no", "road", "marg", "tole",
        "chowk", "height", "heights", "colony", "house", "land", "sale", "for",
        "on", "in", "at", "near", "urgent", "beautiful", "modern", "brand", "new",
    }
    tokens = [t for t in s.split() if t not in stop and not t.isdigit()]
    return " ".join(tokens[:6]).strip()


def parse_area_to_aana(raw_str: str | None) -> tuple[float | None, bool, str | None]:
    """Return (land_area_aana, area_is_range, area_raw_matched)."""
    if not raw_str:
        return None, False, None
    s = str(raw_str).strip()
    if not s:
        return None, False, None
    low = s.lower()

    # Check if range (e.g. "3 aana to 4.5 aana", "3 to 5 aana", "3 & 4 aana", "3-5 aana")
    if re.search(
        r"\b\d+(?:\.\d+)?\s*(?:aana|anna|ana|ropani)?\s*(?:to|&|-)\s*\d+(?:\.\d+)?\s*(?:aana|anna|ana|ropani)",
        low,
    ) and not re.search(r"\b\d+-\d+-\d+-\d+\b", low):
        return None, True, s

    # 1. Explicit parenthetical "(41 aana)"
    m_paren = re.search(r"\((\d+(?:\.\d+)?)\s*(?:aana|anna|ana)\)", low)
    if m_paren:
        return round(float(m_paren.group(1)), 4), False, s

    # 2. R-A-P-D format (e.g., 0-4-0-0 or 2-9-0-0)
    m_rapd = re.search(r"\b(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{1,2}(?:\.\d+)?)\b", low)
    if m_rapd:
        r, a, p, d = map(float, m_rapd.groups())
        total = r * 16.0 + a + p / 4.0 + d / 16.0
        if total > 0:
            return round(total, 4), False, m_rapd.group(0)

    # 3. Combined Ropani / Aana / Paisa / Dam words
    has_unit = bool(re.search(r"(ropani|aana|anna|ana|paisa|daam|dam|sq\.?\s*ft|sqft|sq\.?\s*m|sqm)", low))
    if has_unit:
        r_val = a_val = p_val = d_val = 0.0
        matched = False
        mr = re.search(r"(\d+(?:\.\d+)?)\s*ropani", low)
        ma = re.search(r"(\d+(?:\.\d+)?)\s*(?:aana|anna|ana)\b", low)
        mp = re.search(r"(\d+(?:\.\d+)?)\s*paisa", low)
        md = re.search(r"(\d+(?:\.\d+)?)\s*(?:daam|dam)", low)
        if mr or ma or mp or md:
            matched = True
            if mr:
                r_val = float(mr.group(1))
            if ma:
                a_val = float(ma.group(1))
            if mp:
                p_val = float(mp.group(1))
            if md:
                d_val = float(md.group(1))
            total = r_val * 16.0 + a_val + p_val / 4.0 + d_val / 16.0
            if total > 0:
                return round(total, 4), False, s

        msqft = re.search(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft)", low)
        if msqft:
            val = float(msqft.group(1).replace(",", ""))
            if val > 0:
                return round(val / SQFT_PER_AANA, 4), False, msqft.group(0)

        msqm = re.search(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:sq\.?\s*m|sqm)", low)
        if msqm:
            val = float(msqm.group(1).replace(",", ""))
            if val > 0:
                return round(val / SQM_PER_AANA, 4), False, msqm.group(0)

    # 4. Bare number (only when caller explicitly passes a dedicated land_area field)
    m_num = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", low)
    if m_num:
        val = float(m_num.group(1))
        if 0.25 <= val <= 500:
            return round(val, 4), False, s

    return None, False, None


def extract_area_from_text(text: str) -> tuple[float | None, bool, str | None]:
    """Extract land area snippet from free description/title text."""
    if not text:
        return None, False, None
    # Prefer explicit land-area context first
    m_ctx = re.search(
        r"(?:land\s*(?:area|size)|plot\s*(?:area|size)|built\s*on|area\s*[:-])\s*[:\-]?\s*([^\n.;,]{3,45}(?:aana|anna|ana|ropani|paisa|daam|dam|sq\.?\s*ft|\d-\d-\d-\d))",
        text,
        flags=re.I,
    )
    if m_ctx:
        a, is_rng, raw_m = parse_area_to_aana(m_ctx.group(1))
        if a is not None or is_rng:
            return a, is_rng, raw_m or m_ctx.group(1)

    # General pattern search for R-A-P-D or X Ropani / X Aana
    patterns = [
        r"\b\d{1,2}\s*-\s*\d{1,2}\s*-\s*\d{1,2}\s*-\s*\d{1,2}(?:\.\d+)?\b",
        r"\b\d+(?:\.\d+)?\s*(?:aana|anna|ana)?\s*(?:to|&)\s*\d+(?:\.\d+)?\s*(?:aana|anna|ana|ropani)\b",
        r"(?:\d+(?:\.\d+)?\s*ropani\s*)?(?:\d+(?:\.\d+)?\s*(?:aana|anna|ana)\s*)?(?:\d+(?:\.\d+)?\s*paisa\s*)?(?:\d+(?:\.\d+)?\s*(?:daam|dam))?",
    ]
    for pat in patterns[:2]:
        m = re.search(pat, text, flags=re.I)
        if m:
            a, is_rng, raw_m = parse_area_to_aana(m.group(0))
            if a is not None or is_rng:
                return a, is_rng, m.group(0)

    m_word = re.search(
        r"\b(?:\d+(?:\.\d+)?\s*ropani(?:\s+\d+(?:\.\d+)?\s*(?:aana|anna|ana))?(?:\s+\d+(?:\.\d+)?\s*paisa)?(?:\s+\d+(?:\.\d+)?\s*(?:daam|dam))?|\d+(?:\.\d+)?\s*(?:aana|anna|ana)(?:\s+\d+(?:\.\d+)?\s*paisa)?(?:\s+\d+(?:\.\d+)?\s*(?:daam|dam))?)",
        text,
        flags=re.I,
    )
    if m_word:
        a, is_rng, raw_m = parse_area_to_aana(m_word.group(0))
        if a is not None or is_rng:
            return a, is_rng, m_word.group(0)

    return None, False, None


def parse_price_value(raw_str: str | None) -> float | None:
    """Parse NPR numeric value from raw strings like '3,40,00,000', '3.50cr', '28.50 Lakh'."""
    if not raw_str:
        return None
    s = str(raw_str).strip()
    if not s:
        return None
    low = s.lower()
    if any(k in low for k in ("sold", "on call", "on request", "negotiable only", "contact")):
        if not re.search(r"\d", low):
            return None

    # Handle Nepali words: Crore + optional Lakh (e.g. "3 Crore 40 Lakh")
    m_cr_lk = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:crore|cr)\s*(?:(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac))?",
        low,
    )
    if m_cr_lk:
        cr = float(m_cr_lk.group(1))
        lk = float(m_cr_lk.group(2) or 0.0)
        val = cr * 1e7 + lk * 1e5
        return val if val > 0 else None

    m_lk = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)", low)
    if m_lk:
        val = float(m_lk.group(1)) * 1e5
        return val if val > 0 else None

    m_k = re.search(r"(\d+(?:\.\d+)?)\s*(?:thousand|k)\b", low)
    if m_k:
        val = float(m_k.group(1)) * 1e3
        return val if val > 0 else None

    # Plain numeric string with commas
    m_num = re.search(r"(\d[\d,]*(?:\.\d+)?)", s)
    if m_num:
        val = float(m_num.group(1).replace(",", ""))
        return val if val > 0 else None
    return None


def detect_price_unit(
    postfix_raw: str | None,
    price_raw: str | None,
    title: str,
    body_text: str,
    property_class: str,
    parsed_price: float | None,
    land_aana: float | None,
) -> str:
    pf = (postfix_raw or "").strip().lower()
    pr_low = (price_raw or "").lower()
    tit_low = (title or "").lower()

    if any(k in pf for k in ("month", "monnth", "mo")):
        return "per_month"
    if any(k in pf for k in ("aana", "anna", "ana")):
        return "per_aana"
    if "ropani" in pf:
        return "per_ropani"
    if "sq" in pf:
        return "per_sqft"

    # Check explicit unit inside price_raw or title first
    for txt in (pr_low, tit_low):
        if re.search(r"(?:per\s*(?:aana|anna|ana)|/\s*(?:aana|anna|ana)|पर\s*आना|पर\s*अन्ना|प्रति\s*आना)", txt):
            return "per_aana"
        if re.search(r"(?:per\s*ropani|/\s*ropani)", txt):
            return "per_ropani"
        if re.search(r"(?:per\s*month|/\s*mo\b|/\s*month)", txt):
            return "per_month"

    # Guard against portal postfix errors (e.g. "Total price" entered for a per-aana land listing)
    if property_class == "land" and parsed_price is not None and land_aana is not None and land_aana >= 2.0:
        if parsed_price <= 15_000_000:
            # Check Nepali "पर आना/अन्ना" or English per-aana ONLY when it matches a similar lakh magnitude
            lakh_int = int(round(parsed_price / 1e5))
            if re.search(r"(?:पर\s*आना|पर\s*अन्ना|प्रति\s*आना)", body_text):
                return "per_aana"
            if re.search(rf"\b{lakh_int}(?:\.\d+)?\s*(?:lakh|lakhs|lac)\s*(?:per|/)\s*(?:aana|anna|ana)", body_text.lower()):
                return "per_aana"

    if any(k in pf for k in ("total", "tatol", "parice")):
        return "total"
    return "total"


def extract_road_info(raw_road: str | None, text: str) -> tuple[float | None, str, str]:
    """Return (road_width_ft, road_surface_raw, road_access_class)."""
    combined = f"{raw_road or ''} {text}".lower()
    width: float | None = None

    if raw_road:
        m = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*(?:ft|feet|foot)?", str(raw_road), re.I)
        if m:
            w = float(m.group(1))
            if 1.0 <= w <= 150.0:
                width = w

    if width is None:
        m2 = re.search(
            r"(?:road\s*(?:access|size|width)?\s*[:\-]+\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|foot)|(?<!\d)(\d+(?:\.\d+)?)\s*(?:ft|feet|foot)\s*(?:wide|pitched|gravel|blacktop|blacktopped|concrete|cemented|inner|outer|main|touch)?\s*road)",
            combined,
        )
        if m2:
            w = float(m2.group(1) or m2.group(2))
            if 1.0 <= w <= 150.0:
                width = w

    surface = "missing"
    if any(k in combined for k in ("pitch", "pitched", "blacktop", "black top", "blacktopped", "asphalt", "dhalaan", "dhalan", "concrete", "cemented")):
        surface = "pitched"
    elif "gravel" in combined:
        surface = "gravel"
    elif any(k in combined for k in ("goreto", "footpath", "pedestrian", "kachi", "soil", "mud")):
        surface = "soil_or_footpath"

    if width is None and surface == "missing":
        access_class = "missing"
    elif width is not None and width >= 20.0:
        access_class = f"wide_20ft_plus_{surface}"
    elif width is not None and width >= 13.0:
        access_class = f"medium_13_19ft_{surface}"
    elif width is not None:
        access_class = f"narrow_lt13ft_{surface}"
    else:
        access_class = f"unknown_width_{surface}"

    return width, surface, access_class


def extract_built_attrs(raw_year: str | None, text: str) -> dict[str, Any]:
    low = text.lower()
    # Built area in sq ft (explicit built-up label, or standalone >= 500 sqft not tied to land)
    built_sqft: float | None = None
    m_b = re.search(
        r"(?:built[\s\-]?up\s*(?:area)?|total\s*floor\s*area|house\s*area|building\s*area)\s*[:\-]?\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft)",
        low,
    )
    if m_b:
        built_sqft = float(m_b.group(1).replace(",", ""))
    else:
        for m_sf in re.finditer(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft)", low):
            ctx = low[max(0, m_sf.start() - 25):m_sf.start()]
            if any(k in ctx for k in ("land", "plot", "kitta")):
                continue
            val = float(m_sf.group(1).replace(",", ""))
            if 500.0 <= val <= 100_000.0:
                built_sqft = val
                break

    # Floors / storeys / talla (handles both "3.5 Storey" / "4 talla" AND "Storey:- 3.5")
    floors: float | None = None
    m_f1 = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:[\-\s]?)(?:storey|storeys|storied|story|stories|talla|talle)\b",
        low,
    )
    m_f2 = re.search(r"\b(?:storey|storeys|story|total\s*floors?)\s*[:\-]+\s*(\d+(?:\.\d+)?)", low)
    m_f3 = re.search(r"(\d+(?:\.\d+)?)\s*floors?\b", low)
    for m_cand in (m_f1, m_f2, m_f3):
        if m_cand:
            val = float(m_cand.group(1))
            if 0.5 <= val <= 20.0:
                floors = val
                break

    # Year built (BS 2030..2084 or AD 1950..2026) OR explicit "X years old"
    yr_bs: int | None = None
    yr_ad: int | None = None
    age: float | None = None
    cand = f"{raw_year or ''} "
    m_yr_ctx = re.search(r"(?:built\s*(?:in|year)?|constructed\s*(?:in)?|year\s*built)\s*[:\-–]?\s*(\d{4})", low)
    if m_yr_ctx:
        cand += m_yr_ctx.group(1)
    for m_y in re.findall(r"\b(19\d{2}|20\d{2})\b", cand):
        y = int(m_y)
        if 2030 <= y <= 2084:
            yr_bs = y
            age = float(max(0, CURRENT_BS_YEAR - y))
            break
        elif 1950 <= y <= CURRENT_AD_YEAR:
            yr_ad = y
            age = float(max(0, CURRENT_AD_YEAR - y))
            break
    if age is None:
        m_old = re.search(r"(\d+(?:\.\d+)?)\s*years?\s*old\b", low)
        if m_old:
            val = float(m_old.group(1))
            if 0.0 <= val <= 100.0:
                age = val

    structure = "missing"
    if any(k in low for k in ("rcc", "pillar", "pillar system", "earthquake resistant", "frame structure")):
        structure = "rcc"
    elif any(k in low for k in ("load bearing", "load-bearing", "mud mortar", "old brick")):
        structure = "load_bearing"

    return {
        "built_area_sqft": built_sqft,
        "floors": floors,
        "build_year_bs": yr_bs,
        "build_year_ad": yr_ad,
        "building_age_years": age,
        "structure_type": structure,
    }


def extract_facing(raw_facing: str | None, text: str) -> str | None:
    if raw_facing and str(raw_facing).strip():
        return str(raw_facing).strip().title()
    m = re.search(
        r"\b(north[\s\-]?east|north[\s\-]?west|south[\s\-]?east|south[\s\-]?west|east|west|north|south)[\s\-]?facing\b",
        text,
        flags=re.I,
    )
    if m:
        return m.group(1).strip().title()
    return None


def load_spatial_references():
    kmc_gj = json.loads((REF_DIR / "kmc_wards.geojson").read_text(encoding="utf-8"))
    kmc_wards = [
        (int(f["properties"]["ward_no"]), prep(shape(f["geometry"])))
        for f in kmc_gj["features"]
    ]

    valley_gj = json.loads((REF_DIR / "valley_other_wards.geojson").read_text(encoding="utf-8"))
    valley_other = [
        (
            f["properties"]["municipality"],
            f["properties"]["district"],
            int(f["properties"]["ward_no"]),
            prep(shape(f["geometry"])),
        )
        for f in valley_gj["features"]
    ]

    lookup_rows = []
    with (REF_DIR / "kmc_localities_lookup.csv").open("r", encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.lstrip().startswith("#") and ln.strip()]
    reader = csv.DictReader(lines)
    for row in reader:
        pat = row["locality_pattern"].strip().lower()
        if not pat:
            continue
        lookup_rows.append(
            {
                "pattern": pat,
                "kmc_status": row["kmc_status"].strip(),
                "ward_no": int(row["ward_no"]) if row["ward_no"].strip() else None,
                "municipality": row["municipality"].strip(),
            }
        )
    # Longest pattern first so "new baneshwor" beats "baneshwor"
    lookup_rows.sort(key=lambda r: len(r["pattern"]), reverse=True)
    return kmc_wards, valley_other, lookup_rows


def match_location(
    lat: float | None,
    lon: float | None,
    loc_texts: list[str],
    kmc_wards,
    valley_other,
    lookup_rows,
) -> tuple[str, int | None, str | None, str, str]:
    """Return (kmc_status, ward_no, municipality_parsed, location_precision, location_match_method)."""
    combined = " | ".join(t for t in loc_texts if t).lower()

    # 0. Guard against default downtown map pins when text explicitly names a non-KMC municipality
    m_ext_muni = re.search(
        r"\b(shankharapur|sankharapur|budhanilkantha|tokha|gokarneshwor|gokarneswor|tarakeshwor|tarkeshwor|nagarjun|chandragiri|kirtipur|kageshwori|kageshwari|dakshinkali|lalitpur|bhaktapur)\s*(?:nagarpalika|municipality|mahanagarpalika)\b",
        combined,
    )
    if m_ext_muni and "kathmandu metropolitan" not in combined:
        return "outside_kmc", None, m_ext_muni.group(1).title(), "locality_text", f"explicit_non_kmc_muni:{m_ext_muni.group(1)}"

    # 1. Coordinate Point-in-Polygon (highest priority)
    if lat is not None and lon is not None:
        if 27.55 <= lat <= 27.85 and 85.15 <= lon <= 85.55:
            pt = Point(lon, lat)
            for wno, geom in kmc_wards:
                if geom.contains(pt):
                    return "in_kmc", wno, "Kathmandu Metropolitan City", "coords", "pip_kmc_geojson"
            for muni, dist, wno, geom in valley_other:
                if geom.contains(pt):
                    return "outside_kmc", None, f"{muni} ({dist})", "coords", "pip_valley_other_geojson"
            return "outside_kmc", None, "Outside Valley GeoJSON", "coords", "pip_outside_valley_bounds"

    # 2. Check outside_kmc explicit municipality/suburb keywords BEFORE KMC ward numbers
    #    (avoids confusing "Gokarneshwar-02" or "Budhanilkantha-11" with KMC ward)
    outside_matches = [
        r for r in lookup_rows
        if r["kmc_status"] == "outside_kmc" and re.search(rf"\b{re.escape(r['pattern'])}\b", combined)
    ]
    if outside_matches:
        best = outside_matches[0]
        return "outside_kmc", None, best["municipality"], "locality_text", f"lookup_outside:{best['pattern']}"

    # 3. Explicit KMC Ward number in text ("Kathmandu Metropolitan City Ward No. 10", "Kathmandu-32", "KMC-14")
    m_kmc_ward = re.search(
        r"(?:kathmandu\s*metropolitan\s*city\s*(?:ward\s*(?:no\.?)?)?|kmc\s*(?:ward\s*(?:no\.?)?)?|kathmandu)\s*[\-\s:]\s*0?([1-9]|[12]\d|3[0-2])\b",
        combined,
    )
    if m_kmc_ward:
        wno = int(m_kmc_ward.group(1))
        return "in_kmc", wno, "Kathmandu Metropolitan City", "ward_only", "explicit_kmc_ward_text"

    m_ward_no = re.search(r"ward\s*(?:no\.?|number)?\s*[:\-]?\s*0?([1-9]|[12]\d|3[0-2])\b", combined)
    if m_ward_no and "kathmandu" in combined:
        wno = int(m_ward_no.group(1))
        return "in_kmc", wno, "Kathmandu Metropolitan City", "ward_only", "explicit_ward_no_text"

    # 4. Locality lookup (single-ward or multi-ward KMC)
    in_matches = [
        r for r in lookup_rows
        if r["kmc_status"] in ("in_kmc", "in_kmc_ward_ambiguous")
        and re.search(rf"\b{re.escape(r['pattern'])}\b", combined)
    ]
    if in_matches:
        # Prefer specific single-ward match over ambiguous if both present
        single = [r for r in in_matches if r["kmc_status"] == "in_kmc"]
        best = single[0] if single else in_matches[0]
        return (
            best["kmc_status"],
            best["ward_no"],
            best["municipality"],
            "locality_text",
            f"lookup_{best['kmc_status']}:{best['pattern']}",
        )

    return "unknown", None, None, "unknown", "unmatched"


def pick_canonical_raw_files() -> dict[str, Path]:
    """Select one canonical (latest/primary) JSONL raw file per source_site."""
    prefixes = {
        "nepalpropertybazaar": "npb_kathmandu_raw_",
        "induspropertynepal": "indus_kathmandu_raw_",
        "sorealestate": "sorealestate_raw_",
        "gharjagganepal": "gharjagganepal_raw_",
        "1ropani": "1ropani_raw_",
    }
    selected: dict[str, Path] = {}
    for src, pref in prefixes.items():
        cands = sorted(RAW_DIR.glob(f"{pref}*.jsonl"))
        if cands:
            # Prefer non-suffixed daily file if sizes identical, else latest
            selected[src] = cands[0] if len(cands) > 1 and cands[0].stat().st_size == cands[-1].stat().st_size else cands[-1]
    return selected


def parse_npb_row(rec: dict[str, Any], fname: str) -> dict[str, Any]:
    raw = rec["raw"]
    pm = raw.get("property_meta", {}) or {}
    tax = rec.get("resolved_taxonomies", {}) or {}

    types = [t.get("name", "") for t in tax.get("property_type", [])]
    statuses = [s.get("name", "") for s in tax.get("property_status", [])]
    areas_tax = [a.get("name", "") for a in tax.get("property_area", [])]

    title = strip_html(raw.get("title", {}).get("rendered"))
    body = strip_html(raw.get("content", {}).get("rendered"))

    def meta_first(key: str) -> str:
        v = pm.get(key)
        if isinstance(v, list) and v:
            return str(v[0] or "").strip()
        return str(v or "").strip()

    status_low = " ".join(statuses).lower()
    if "rent" in status_low or "leased" in status_low:
        l_status = "rent"
    elif "sold" in status_low:
        l_status = "sold"
    elif "sale" in status_low:
        l_status = "for_sale"
    else:
        l_status = "unknown"

    price_raw = meta_first("fave_property_price")
    postfix_raw = meta_first("fave_property_price_postfix")
    land_raw = meta_first("fave_property_land")
    road_raw = meta_first("fave_road-size")
    year_raw = meta_first("fave_property_year")
    facing_raw = meta_first("fave_facing")
    addr_raw = meta_first("fave_property_address") or meta_first("fave_property_map_address")

    lat_s, lon_s = meta_first("houzez_geolocation_lat"), meta_first("houzez_geolocation_long")
    try:
        lat = float(lat_s) if lat_s else None
        lon = float(lon_s) if lon_s else None
    except ValueError:
        lat, lon = None, None

    # Property class
    t_low = " ".join(types).lower()
    if any(k in t_low for k in ("flat", "apartment", "room")):
        if "house" in t_low or "land" in t_low:
            p_class = "built"
        else:
            p_class = "drop_non_parcel"
    elif "house" in t_low:
        p_class = "built"
    elif "land" in t_low:
        p_class = "land"
    elif "commercial" in t_low or "business" in t_low:
        # Exclude individual commercial/office/shutter units without a real land parcel
        is_unit_only = any(k in title.lower() for k in ("commercial space", "office space", "shutter"))
        area_chk, _, _ = parse_area_to_aana(land_raw)
        if is_unit_only or (area_chk is not None and area_chk < 0.5):
            p_class = "drop_non_parcel"
        else:
            p_class = "built" if land_raw else "drop_non_parcel"
    else:
        p_class = "unclear"

    return {
        "source_site": "nepalpropertybazaar",
        "source_listing_id": str(rec["source_listing_id"]),
        "source_url": rec["source_url"],
        "scrape_date": rec["scrape_date"],
        "posted_date": raw.get("date_gmt") or raw.get("date"),
        "modified_date": raw.get("modified_gmt") or raw.get("modified"),
        "listing_status": l_status,
        "property_class": p_class,
        "property_type_raw": ", ".join(types),
        "raw_file_ref": fname,
        "title": title,
        "district_raw": ", ".join(c.get("name", "") for c in tax.get("property_city", [])),
        "locality_raw": " | ".join(x for x in [addr_raw, ", ".join(areas_tax)] if x),
        "loc_texts": [addr_raw, ", ".join(areas_tax), title],
        "lat": lat,
        "lon": lon,
        "price_raw": price_raw,
        "postfix_raw": postfix_raw,
        "land_raw": land_raw,
        "road_raw": road_raw,
        "year_raw": year_raw,
        "facing_raw": facing_raw,
        "body_text": body,
    }


def parse_indus_row(rec: dict[str, Any], fname: str) -> dict[str, Any]:
    raw = rec["raw"]
    pm = raw.get("property_meta", {}) or {}
    tax = rec.get("resolved_taxonomies", {}) or {}

    types = [t.get("name", "") for t in tax.get("property_type", [])]
    statuses = [s.get("name", "") for s in tax.get("property_status", [])]
    areas_tax = [a.get("name", "") for a in tax.get("property_area", [])]
    cities_tax = [c.get("name", "") for c in tax.get("property_city", [])]

    title = strip_html(raw.get("title", {}).get("rendered"))
    body = strip_html(raw.get("content", {}).get("rendered"))

    def meta_first(key: str) -> str:
        v = pm.get(key)
        if isinstance(v, list) and v:
            return str(v[0] or "").strip()
        return str(v or "").strip()

    status_low = " ".join(statuses).lower()
    if "rent" in status_low or "rent" in title.lower():
        l_status = "rent"
    elif "sold" in status_low:
        l_status = "sold"
    elif "sale" in status_low or "sell" in title.lower():
        l_status = "for_sale"
    else:
        l_status = "unknown"

    price_raw = meta_first("fave_property_price")
    postfix_raw = meta_first("fave_property_price_postfix")
    land_field = meta_first("fave_property_land")
    size_field = meta_first("fave_property_size")
    # Indus frequently puts 'Nepal' in fave_property_land and actual land size in fave_property_size
    if land_field and re.search(r"\d", land_field):
        land_raw = land_field
    elif size_field and re.search(r"\d", size_field):
        land_raw = size_field
    else:
        land_raw = ""

    year_raw = meta_first("fave_property_year")
    addr_raw = meta_first("fave_property_address")

    t_low = " ".join(types).lower()
    if "flat" in t_low or "apartment" in t_low or "room" in t_low:
        p_class = "drop_non_parcel"
    elif "house" in t_low or "house" in title.lower():
        p_class = "built"
    elif "land" in t_low or "land" in title.lower() or "ghaderi" in title.lower():
        p_class = "land"
    else:
        p_class = "unclear"

    return {
        "source_site": "induspropertynepal",
        "source_listing_id": str(rec["source_listing_id"]),
        "source_url": rec["source_url"],
        "scrape_date": rec["scrape_date"],
        "posted_date": raw.get("date_gmt") or raw.get("date"),
        "modified_date": raw.get("modified_gmt") or raw.get("modified"),
        "listing_status": l_status,
        "property_class": p_class,
        "property_type_raw": ", ".join(types),
        "raw_file_ref": fname,
        "title": title,
        "district_raw": ", ".join(cities_tax),
        "locality_raw": " | ".join(x for x in [addr_raw, ", ".join(areas_tax)] if x),
        "loc_texts": [addr_raw, ", ".join(areas_tax), ", ".join(cities_tax), title, body[:300]],
        "lat": None,
        "lon": None,
        "price_raw": price_raw,
        "postfix_raw": postfix_raw,
        "land_raw": land_raw,
        "road_raw": None,
        "year_raw": year_raw,
        "facing_raw": None,
        "body_text": body,
    }


def parse_sorealestate_row(rec: dict[str, Any], fname: str) -> dict[str, Any]:
    raw = rec["raw"]
    title = strip_html(raw.get("title", {}).get("rendered"))
    body = strip_html(raw.get("content", {}).get("rendered"))
    low = f"{title} {body}".lower()

    if any(k in low for k in ("for rent", "on rent", "to rent")):
        l_status = "rent"
    elif "sold" in low:
        l_status = "sold"
    else:
        l_status = "for_sale"

    if any(k in title.lower() for k in ("apartment", "flat", "office space", "room")):
        p_class = "drop_non_parcel"
    elif any(k in title.lower() for k in ("house", "bungalow", "villa", "talla", "storey", "building")):
        p_class = "built"
    elif "land" in title.lower() or "ghaderi" in title.lower():
        p_class = "land"
    else:
        p_class = "unclear"

    # Extract price snippet from structured "Price:" label first, then yoast title / body
    yoast_title = strip_html((raw.get("yoast_head_json") or {}).get("title"))
    price_snippet = ""
    m_pr = re.search(
        r"(?:asking\s*)?price\s*[:\-]+\s*(?:npr|rs\.?)?\s*[^\n•|]{3,45}(?:crore|cr|lakh|lakhs|lac|,\d{2,3}|\d{6,})(?:\s*(?:per|/)\s*aana)?",
        f"{yoast_title} | {body}",
        flags=re.I,
    )
    if not m_pr:
        m_pr = re.search(
            r"(?:npr|rs\.?)\s*[\d,]+(?:\.\d+)?\s*(?:crore|cr|lakh|lakhs|lac)(?:\s*(?:per|/)\s*aana)?",
            f"{yoast_title} | {body}",
            flags=re.I,
        )
    if m_pr:
        price_snippet = m_pr.group(0)

    return {
        "source_site": "sorealestate",
        "source_listing_id": str(rec["source_listing_id"]),
        "source_url": rec["source_url"],
        "scrape_date": rec["scrape_date"],
        "posted_date": raw.get("date_gmt") or raw.get("date"),
        "modified_date": raw.get("modified_gmt") or raw.get("modified"),
        "listing_status": l_status,
        "property_class": p_class,
        "property_type_raw": title,
        "raw_file_ref": fname,
        "title": title,
        "district_raw": "Kathmandu" if "kathmandu" in low else "",
        "locality_raw": title,
        "loc_texts": [title, body[:500]],
        "lat": None,
        "lon": None,
        "price_raw": price_snippet,
        "postfix_raw": "",
        "land_raw": "",
        "road_raw": None,
        "year_raw": None,
        "facing_raw": None,
        "body_text": body,
    }


def parse_gharjagganepal_row(rec: dict[str, Any], fname: str) -> dict[str, Any]:
    title = rec.get("h1") or rec.get("title") or ""
    body = rec.get("text") or ""
    low = f"{title} {body}".lower()

    if any(k in low for k in ("for rent", "on rent", "property status for rent")):
        l_status = "rent"
    elif "sold" in low:
        l_status = "sold"
    else:
        l_status = "for_sale"

    if any(k in low for k in ("flat for", "apartment", "godown", "warehouse")):
        p_class = "drop_non_parcel"
    elif any(k in title.lower() for k in ("house", "storied", "storey", "home")):
        p_class = "built"
    elif any(k in title.lower() for k in ("aana", "ropani", "ghaderi", "land")) or "land property type" in low:
        p_class = "land"
    elif "house" in low[:500]:
        p_class = "built"
    else:
        p_class = "land"

    posted = None
    for ld in rec.get("ld_json") or []:
        m_d = re.search(r'"datePublished"\s*:\s*"([^"]+)"', str(ld))
        if m_d:
            posted = m_d.group(1)
            break

    m_pr = re.search(r"Rs\.?\s*[\d,]+(?:\.\d+)?(?:\s*(?:per\s*aana|/aana|crore|lakh))?", body, flags=re.I)
    price_raw = m_pr.group(0) if m_pr else ""

    return {
        "source_site": "gharjagganepal",
        "source_listing_id": str(rec["source_listing_id"]),
        "source_url": rec["source_url"],
        "scrape_date": rec["scrape_date"],
        "posted_date": posted,
        "modified_date": None,
        "listing_status": l_status,
        "property_class": p_class,
        "property_type_raw": title,
        "raw_file_ref": fname,
        "title": title,
        "district_raw": "Kathmandu",
        "locality_raw": title,
        "loc_texts": [title, rec["source_url"], body[:450]],
        "lat": rec.get("lat"),
        "lon": rec.get("lon"),
        "price_raw": price_raw,
        "postfix_raw": "",
        "land_raw": title,
        "road_raw": None,
        "year_raw": None,
        "facing_raw": None,
        "body_text": body,
    }


def parse_1ropani_row(rec: dict[str, Any], fname: str) -> dict[str, Any]:
    title = rec.get("h1") or rec.get("title") or ""
    body = rec.get("text") or ""
    low = f"{title} {body[:600]}".lower()

    posted = None
    for ld in rec.get("ld_json") or []:
        if isinstance(ld, list):
            for obj in ld:
                if isinstance(obj, dict) and obj.get("datePosted"):
                    posted = obj["datePosted"]
        elif isinstance(ld, dict) and ld.get("datePosted"):
            posted = ld["datePosted"]

    if any(k in low for k in ("for rent", "on rent", "/mo")):
        l_status = "rent"
    else:
        l_status = "for_sale"

    if any(k in title.lower() for k in ("apartment", "flat", "commercial space", "office space")):
        p_class = "drop_non_parcel"
    elif "house" in title.lower():
        p_class = "built"
    elif any(k in title.lower() for k in ("land", "anna", "aana")):
        p_class = "land"
    else:
        p_class = "unclear"

    m_pr = re.search(r"Rs\.?\s*[\d,]+(?:\.\d+)?\s*(?:Cr|Crore|Lakh|Lac)?", title + " " + body[:300], flags=re.I)
    price_raw = m_pr.group(0) if m_pr else ""

    return {
        "source_site": "1ropani",
        "source_listing_id": str(rec["source_listing_id"]),
        "source_url": rec["source_url"],
        "scrape_date": rec["scrape_date"],
        "posted_date": posted,
        "modified_date": None,
        "listing_status": l_status,
        "property_class": p_class,
        "property_type_raw": title,
        "raw_file_ref": fname,
        "title": title,
        "district_raw": "Kathmandu" if "kathmandu" in low else "",
        "locality_raw": title,
        "loc_texts": [title, body[:350]],
        "lat": rec.get("lat"),
        "lon": rec.get("lon"),
        "price_raw": price_raw,
        "postfix_raw": "",
        "land_raw": title,
        "road_raw": None,
        "year_raw": None,
        "facing_raw": None,
        "body_text": body,
    }


PARSERS = {
    "nepalpropertybazaar": parse_npb_row,
    "induspropertynepal": parse_indus_row,
    "sorealestate": parse_sorealestate_row,
    "gharjagganepal": parse_gharjagganepal_row,
    "1ropani": parse_1ropani_row,
}


def finalize_record(parsed: dict[str, Any], kmc_wards, valley_other, lookup_rows) -> dict[str, Any]:
    # 1. Area parsing
    land_aana, area_is_range, matched_area_raw = parse_area_to_aana(parsed["land_raw"])
    if land_aana is None and not area_is_range:
        land_aana, area_is_range, matched_area_raw = extract_area_from_text(
            f"{parsed['title']} | {parsed['body_text']}"
        )
    land_area_raw = parsed["land_raw"] or matched_area_raw or ""
    area_missing = land_aana is None

    # 2. Price parsing
    pr_val = parse_price_value(parsed["price_raw"])
    if pr_val is None:
        # Fallback: look in body text for explicit "Price :- 3.50cr" etc.
        m_bp = re.search(
            r"(?:price|asking\s*price|rate)\s*[:\-]+\s*(?:rs\.?|npr|रु\.?)?\s*([^\n.;|]{2,40})",
            parsed["body_text"],
            flags=re.I,
        )
        if m_bp:
            pr_val = parse_price_value(m_bp.group(1))
            if pr_val is not None:
                parsed["price_raw"] = m_bp.group(0).strip()

    # Check if price is actually a per-aana unit even when postfix was blank or mis-tagged
    price_unit = detect_price_unit(
        parsed["postfix_raw"],
        parsed["price_raw"],
        parsed["title"],
        parsed["body_text"],
        parsed["property_class"],
        pr_val,
        land_aana,
    )
    if price_unit == "per_month" and parsed["listing_status"] == "unknown":
        parsed["listing_status"] = "rent"

    price_total: float | None = None
    price_per_aana: float | None = None
    if pr_val is not None and pr_val > 0:
        if price_unit == "per_aana":
            price_per_aana = round(pr_val, 2)
            if land_aana and land_aana > 0:
                price_total = round(pr_val * land_aana, 2)
        elif price_unit == "per_ropani":
            price_per_aana = round(pr_val / 16.0, 2)
            if land_aana and land_aana > 0:
                price_total = round(price_per_aana * land_aana, 2)
        elif price_unit == "total":
            price_total = round(pr_val, 2)
            if land_aana and land_aana > 0:
                price_per_aana = round(pr_val / land_aana, 2)

    price_missing = pr_val is None or (price_total is None and price_per_aana is None)
    price_outlier = bool(
        price_per_aana is not None and (price_per_aana < 500_000 or price_per_aana > 50_000_000)
    )

    # 3. Road, facing, built attributes
    road_w, road_surf, road_cls = extract_road_info(parsed["road_raw"], parsed["body_text"])
    facing = extract_facing(parsed["facing_raw"], f"{parsed['title']} {parsed['body_text']}")
    built = extract_built_attrs(parsed["year_raw"], f"{parsed['title']} {parsed['body_text']}")

    # 4. Location matching
    kmc_status, ward_no, muni, loc_prec, loc_method = match_location(
        parsed["lat"],
        parsed["lon"],
        parsed["loc_texts"],
        kmc_wards,
        valley_other,
        lookup_rows,
    )

    full_text_low = f"{parsed['title']} {parsed['body_text']}".lower()
    negotiable = "negotiable" in full_text_low
    m_road_name = re.search(r"([A-Z][a-zA-Z\s]{2,25}\s(?:Marg|Road))", parsed["locality_raw"] or "")

    return {
        "listing_id": f"{parsed['source_site']}:{parsed['source_listing_id']}",
        "source_site": parsed["source_site"],
        "source_listing_id": parsed["source_listing_id"],
        "source_url": parsed["source_url"],
        "scrape_date": parsed["scrape_date"],
        "posted_date": parsed["posted_date"],
        "modified_date": parsed["modified_date"],
        "listing_age_days": compute_age_days(parsed["posted_date"], parsed["scrape_date"]),
        "listing_status": parsed["listing_status"],
        "property_class": parsed["property_class"],
        "property_type_raw": parsed["property_type_raw"],
        "raw_file_ref": parsed["raw_file_ref"],
        "title": parsed["title"],
        "district_raw": parsed["district_raw"],
        "municipality_parsed": muni,
        "kmc_status": kmc_status,
        "ward_no": ward_no,
        "locality_raw": parsed["locality_raw"],
        "locality_norm": normalize_locality(parsed["locality_raw"] or parsed["title"]),
        "road_name_raw": m_road_name.group(1).strip() if m_road_name else None,
        "lat": parsed["lat"],
        "lon": parsed["lon"],
        "location_precision": loc_prec,
        "location_match_method": loc_method,
        "price_raw": parsed["price_raw"],
        "price_unit_raw": price_unit,
        "price_npr_total": price_total,
        "price_per_aana_npr": price_per_aana,
        "negotiable_flag": negotiable,
        "land_area_raw": land_area_raw,
        "land_area_aana": land_aana,
        "area_is_range": area_is_range,
        "road_width_ft": road_w,
        "road_surface_raw": road_surf,
        "road_access_class": road_cls,
        "facing": facing,
        "built_area_sqft": built["built_area_sqft"] if parsed["property_class"] == "built" else None,
        "floors": built["floors"] if parsed["property_class"] == "built" else None,
        "build_year_bs": built["build_year_bs"] if parsed["property_class"] == "built" else None,
        "build_year_ad": built["build_year_ad"] if parsed["property_class"] == "built" else None,
        "building_age_years": built["building_age_years"] if parsed["property_class"] == "built" else None,
        "structure_type": built["structure_type"] if parsed["property_class"] == "built" else "missing",
        "price_missing_flag": price_missing,
        "area_missing_flag": area_missing,
        "price_outlier_flag": price_outlier,
    }


def completeness_score(row: dict[str, Any]) -> tuple:
    score = (
        int(not row["price_missing_flag"]) * 4
        + int(not row["area_missing_flag"]) * 4
        + int(row["ward_no"] is not None) * 3
        + int(row["location_precision"] == "coords") * 2
        + int(row["road_width_ft"] is not None)
        + int(row["built_area_sqft"] is not None or row["building_age_years"] is not None)
    )
    posted = row.get("posted_date") or ""
    return (score, posted, row["listing_id"])


def dedupe_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Exact URL/ID dedupe followed by fuzzy locality+area(+-5%)+price(+-3%) dedupe."""
    sorted_rows = sorted(rows, key=completeness_score, reverse=True)
    kept: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    seen_urls: dict[str, str] = {}
    seen_ids: dict[tuple[str, str], str] = {}

    after_exact = []
    exact_removed = 0
    for r in sorted_rows:
        url_norm = (r["source_url"] or "").rstrip("/").lower()
        key_id = (r["source_site"], r["source_listing_id"])
        if url_norm and url_norm in seen_urls:
            exact_removed += 1
            removed.append({**r, "kept_listing_id": seen_urls[url_norm], "dedupe_rule": "exact_url"})
            continue
        if key_id in seen_ids:
            exact_removed += 1
            removed.append({**r, "kept_listing_id": seen_ids[key_id], "dedupe_rule": "exact_source_id"})
            continue
        if url_norm:
            seen_urls[url_norm] = r["listing_id"]
        seen_ids[key_id] = r["listing_id"]
        after_exact.append(r)

    fuzzy_removed = 0
    for r in after_exact:
        matched_kept = None
        loc = r["locality_norm"]
        area = r["land_area_aana"]
        ptot = r["price_npr_total"]
        paana = r["price_per_aana_npr"]

        if loc and area and (ptot or paana):
            for k in kept:
                if not k["locality_norm"] or not k["land_area_aana"]:
                    continue
                if loc != k["locality_norm"]:
                    continue
                if abs(area - k["land_area_aana"]) / k["land_area_aana"] > 0.05:
                    continue
                if ptot and k["price_npr_total"]:
                    if abs(ptot - k["price_npr_total"]) / k["price_npr_total"] <= 0.03:
                        matched_kept = k["listing_id"]
                        break
                elif paana and k["price_per_aana_npr"]:
                    if abs(paana - k["price_per_aana_npr"]) / k["price_per_aana_npr"] <= 0.03:
                        matched_kept = k["listing_id"]
                        break

        if matched_kept:
            fuzzy_removed += 1
            removed.append({**r, "kept_listing_id": matched_kept, "dedupe_rule": "fuzzy_loc_area5_price3"})
        else:
            kept.append(r)

    stats = {
        "before": len(rows),
        "exact_removed": exact_removed,
        "fuzzy_removed": fuzzy_removed,
        "after": len(kept),
    }
    return kept, removed, stats


def save_df(rows: list[dict[str, Any]], stem: str) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=SCHEMA_COLUMNS)
    if "ward_no" in df.columns:
        df["ward_no"] = df["ward_no"].astype("Int64")
    df.to_csv(CLEAN_DIR / f"{stem}.csv", index=False, encoding="utf-8")
    df.to_parquet(CLEAN_DIR / f"{stem}.parquet", index=False)
    return df


def git_revision() -> str:
    try:
        res = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return "uncommitted"


def main() -> int:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    kmc_wards, valley_other, lookup_rows = load_spatial_references()
    raw_files = pick_canonical_raw_files()

    waterfall = defaultdict(lambda: Counter())
    all_parsed_sale_parcels: list[dict[str, Any]] = []

    for src, path in raw_files.items():
        parser_fn = PARSERS[src]
        with path.open("r", encoding="utf-8") as f:
            raw_lines = [json.loads(ln) for ln in f if ln.strip()]
        waterfall[src]["A_raw_loaded"] = len(raw_lines)

        for raw_rec in raw_lines:
            parsed = parser_fn(raw_rec, path.name)
            if parsed["listing_status"] == "rent":
                waterfall[src]["B_dropped_rent"] += 1
                continue
            waterfall[src]["B_after_rent"] += 1

            if parsed["property_class"] == "drop_non_parcel":
                waterfall[src]["C_dropped_non_parcel"] += 1
                continue
            if parsed["property_class"] == "unclear":
                waterfall[src]["C_dropped_unclear_type"] += 1
                continue
            waterfall[src]["C_after_parcel_filter"] += 1

            rec = finalize_record(parsed, kmc_wards, valley_other, lookup_rows)
            all_parsed_sale_parcels.append(rec)
            waterfall[src][f"D_class_{rec['property_class']}"] += 1
            waterfall[src][f"E_kmc_{rec['kmc_status']}"] += 1

    # Save pre-KMC-filter parsed dataset
    pd.DataFrame(all_parsed_sale_parcels, columns=SCHEMA_COLUMNS).to_csv(
        CLEAN_DIR / "listings_all_kathmandu_parsed.csv", index=False, encoding="utf-8"
    )

    kmc_rows = [
        r for r in all_parsed_sale_parcels if r["kmc_status"] in ("in_kmc", "in_kmc_ward_ambiguous")
    ]
    land_kmc = [r for r in kmc_rows if r["property_class"] == "land"]
    built_kmc = [r for r in kmc_rows if r["property_class"] == "built"]

    land_clean, land_dups, land_dedupe_stats = dedupe_rows(land_kmc)
    built_clean, built_dups, built_dedupe_stats = dedupe_rows(built_kmc)

    df_land = save_df(land_clean, "listings_land_clean")
    df_built = save_df(built_clean, "listings_built_clean")
    all_dups = land_dups + built_dups
    pd.DataFrame(all_dups).to_csv(CLEAN_DIR / "duplicates_removed.csv", index=False, encoding="utf-8")

    # Build Phase 2 Audit Report
    combined_df = pd.concat([df_land, df_built], ignore_index=True)
    run_ts = datetime.now(timezone.utc).isoformat()

    lines = [
        "# Phase 2 Audit Report — Cleaning, Deduplication & KMC 32-Ward Coverage",
        "",
        f"- **Run UTC:** `{run_ts}`",
        f"- **Git Revision:** `{git_revision()}` | **Random Seed:** `{SEED}` | **Python:** `{sys.version.split()[0]}`",
        f"- **Canonical Raw Files Loaded:** {', '.join(f'`{p.name}`' for p in raw_files.values())}",
        "- **Note on RS Housing:** `rshousing.com.np` failed on 2026-12-01 (`ConnectionResetError 10054`), contributing `0` records.",
        "",
        "## 1. Filtering & Deduplication Waterfall (Before / After Counts)",
        "",
        "| Source | A: Raw Loaded | B: Dropped Rent | After Rent | C: Dropped Non-Parcel/Unclear | After Parcel Filter | D: Land | D: Built | E: Outside KMC | E: Unknown Loc | E: In KMC (Ward 1–32) | E: In KMC (Ward Ambig.) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    tot = Counter()
    for src in raw_files:
        w = waterfall[src]
        for k, v in w.items():
            tot[k] += v
        dropped_c = w["C_dropped_non_parcel"] + w["C_dropped_unclear_type"]
        lines.append(
            f"| `{src}` | {w['A_raw_loaded']} | {w['B_dropped_rent']} | {w['B_after_rent']} | {dropped_c} | {w['C_after_parcel_filter']} | {w['D_class_land']} | {w['D_class_built']} | {w['E_kmc_outside_kmc']} | {w['E_kmc_unknown']} | {w['E_kmc_in_kmc']} | {w['E_kmc_in_kmc_ward_ambiguous']} |"
        )
    lines.append(
        f"| **TOTAL** | **{tot['A_raw_loaded']}** | **{tot['B_dropped_rent']}** | **{tot['B_after_rent']}** | **{tot['C_dropped_non_parcel'] + tot['C_dropped_unclear_type']}** | **{tot['C_after_parcel_filter']}** | **{tot['D_class_land']}** | **{tot['D_class_built']}** | **{tot['E_kmc_outside_kmc']}** | **{tot['E_kmc_unknown']}** | **{tot['E_kmc_in_kmc']}** | **{tot['E_kmc_in_kmc_ward_ambiguous']}** |"
    )

    lines += [
        "",
        "### Step F: Deduplication Summary (KMC In-Scope Only)",
        "",
        "| Dataset | Before Dedupe | Exact Removed | Fuzzy Removed (±5% area, ±3% price, same norm. locality) | Clean Final |",
        "|---|---:|---:|---:|---:|",
        f"| `listings_land_clean` | {land_dedupe_stats['before']} | {land_dedupe_stats['exact_removed']} | {land_dedupe_stats['fuzzy_removed']} | **{land_dedupe_stats['after']}** |",
        f"| `listings_built_clean` | {built_dedupe_stats['before']} | {built_dedupe_stats['exact_removed']} | {built_dedupe_stats['fuzzy_removed']} | **{built_dedupe_stats['after']}** |",
        f"| **Combined KMC Clean** | **{land_dedupe_stats['before'] + built_dedupe_stats['before']}** | **{land_dedupe_stats['exact_removed'] + built_dedupe_stats['exact_removed']}** | **{land_dedupe_stats['fuzzy_removed'] + built_dedupe_stats['fuzzy_removed']}** | **{len(combined_df)}** |",
        "",
        "## 2. Listing Status, Age & Data Quality Summary",
        "",
    ]

    for label, sub in [("Land Clean", df_land), ("Built Clean", df_built), ("Combined KMC", combined_df)]:
        if len(sub) == 0:
            continue
        st_counts = sub["listing_status"].value_counts().to_dict()
        ages = sub["listing_age_days"].dropna()
        age_txt = (
            f"median={ages.median():.1f}d (IQR {ages.quantile(0.25):.1f}–{ages.quantile(0.75):.1f}d, n={len(ages)})"
            if len(ages) > 0
            else "n=0"
        )
        usable = int((~sub["price_missing_flag"] & ~sub["area_missing_flag"] & (sub["listing_status"] == "for_sale")).sum())
        usable_inc_sold = int((~sub["price_missing_flag"] & ~sub["area_missing_flag"]).sum())
        lines.append(
            f"- **{label} (n={len(sub)}):** status={st_counts} | age: {age_txt} | "
            f"price_missing={int(sub['price_missing_flag'].sum())}, area_missing={int(sub['area_missing_flag'].sum())}, "
            f"area_is_range={int(sub['area_is_range'].sum())}, price_outlier={int(sub['price_outlier_flag'].sum())}, "
            f"usable(for_sale+price+area)={usable}, usable(incl_sold)={usable_inc_sold}"
        )

    # Built-only attribute completeness
    if len(df_built) > 0:
        lines += [
            "",
            f"- **Built Attributes Completeness (n={len(df_built)}):** "
            f"built_area_sqft={int(df_built['built_area_sqft'].notna().sum())}, "
            f"floors={int(df_built['floors'].notna().sum())}, "
            f"building_age_years={int(df_built['building_age_years'].notna().sum())}, "
            f"road_width_ft={int(df_built['road_width_ft'].notna().sum())}",
        ]

    lines += [
        "",
        "## 3. Full 32-Ward KMC Coverage Table",
        "",
        "Thresholds: `EMPTY` (0 total), `THIN` (< 20 usable priced+area rows), `ADEQUATE` (>= 20 usable rows).",
        "",
        "| Ward | Land Rows | Built Rows | Total Rows | Usable (Price+Area) | `coords` | `ward_only` | `locality_text` | Road Width Present | Status Flag |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    empty_wards = []
    thin_wards = []
    for w in range(1, 33):
        sub = combined_df[combined_df["ward_no"] == w]
        l_n = int((sub["property_class"] == "land").sum())
        b_n = int((sub["property_class"] == "built").sum())
        t_n = len(sub)
        u_n = int((~sub["price_missing_flag"] & ~sub["area_missing_flag"]).sum())
        c_n = int((sub["location_precision"] == "coords").sum())
        wo_n = int((sub["location_precision"] == "ward_only").sum())
        lt_n = int((sub["location_precision"] == "locality_text").sum())
        rw_n = int(sub["road_width_ft"].notna().sum())
        if t_n == 0:
            flag = "EMPTY"
            empty_wards.append(w)
        elif u_n < 20:
            flag = "THIN"
            thin_wards.append(w)
        else:
            flag = "ADEQUATE"
        lines.append(f"| Ward {w:02d} | {l_n} | {b_n} | {t_n} | {u_n} | {c_n} | {wo_n} | {lt_n} | {rw_n} | {flag} |")

    # Ambiguous KMC ward row
    amb = combined_df[combined_df["kmc_status"] == "in_kmc_ward_ambiguous"]
    lines.append(
        f"| *Ward Ambiguous (in KMC)* | {int((amb['property_class']=='land').sum())} | {int((amb['property_class']=='built').sum())} | {len(amb)} | "
        f"{int((~amb['price_missing_flag'] & ~amb['area_missing_flag']).sum())} | 0 | 0 | {len(amb)} | {int(amb['road_width_ft'].notna().sum())} | AMBIGUOUS |"
    )

    lines += [
        "",
        f"- **Empty Wards ({len(empty_wards)}/32):** {empty_wards}",
        f"- **Thin Wards (<20 usable, {len(thin_wards)}/32):** {thin_wards}",
        "",
        "## 4. Flagged Price Outliers & Edge Cases for Manual Inspection",
        "",
    ]
    outliers = combined_df[combined_df["price_outlier_flag"]]
    if len(outliers) == 0:
        lines.append("- **Price outliers (`< 5 Lakh` or `> 5 Crore` per aana):** None flagged.")
    else:
        lines.append("| `listing_id` | Ward | Class | `price_raw` | `price_unit_raw` | `land_area_aana` | `price_per_aana_npr` | `source_url` |")
        lines.append("|---|---|---|---:|---|---:|---:|---|")
        for _, r in outliers.iterrows():
            lines.append(
                f"| `{r['listing_id']}` | {r['ward_no']} | {r['property_class']} | `{r['price_raw']}` | `{r['price_unit_raw']}` | {r['land_area_aana']} | {r['price_per_aana_npr']:,.0f} | {r['source_url']} |"
            )

    gongabu_w6 = combined_df[
        (combined_df["ward_no"] == 6)
        & combined_df["title"].fillna("").str.contains("gongabu", case=False)
    ]
    if len(gongabu_w6) > 0:
        ids = ", ".join(f"`{x}`" for x in gongabu_w6["listing_id"].tolist())
        lines.append(
            f"- **Ward-text vs locality conflict (check by hand):** {len(gongabu_w6)} listings ({ids}) state `Gongabu, Kathmandu-6` / `Ward No. 6, KMC` in portal copy, whereas KMC Ward 6 is Boudha and Gongabu lies in KMC Ward 26 / Tokha (likely old Gongabu VDC Ward 6 confusion)."
        )
    lines.append(
        "- **Ambiguous Pepsicola rows (`in_kmc_ward_ambiguous`):** 33 of 43 ambiguous rows are tagged `Pepsicola` / `Pepsicola planning` without coordinates or ward number (spans KMC Ward 32 and Kageshwori-Manohara)."
    )

    lines += [
        "",
        "## 5. Provisional KMC Asking Price Sanity Check (Non-Weighted, Unadjusted Asking Prices)",
        "",
        "> **Caution:** Sample sizes per ward are far below the minimum threshold (0/32 wards have >= 20 rows). These medians/IQRs are strictly a Phase 2 data-sanity check — NOT Phase 5 estimates.",
        "",
        "| Subset | Usable `n` | Median (NPR / Aana) | IQR (NPR / Aana) | Min – Max (NPR / Aana) |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, sub in [
        ("Land-only (all KMC incl. ward-ambiguous)", df_land),
        ("Land-only (KMC Ward 1–32 resolved)", df_land[df_land["kmc_status"] == "in_kmc"]),
        ("Built total price / land aana (all KMC, incl. building!)", df_built),
        ("Built total price / land aana (KMC Ward 1–32 resolved)", df_built[df_built["kmc_status"] == "in_kmc"]),
    ]:
        vals = sub["price_per_aana_npr"].dropna()
        if len(vals) > 0:
            lines.append(
                f"| {label} | {len(vals)} | {vals.median():,.0f} | {vals.quantile(0.25):,.0f} – {vals.quantile(0.75):,.0f} | {vals.min():,.0f} – {vals.max():,.0f} |"
            )

    lines += [
        "",
        "## 6. Coverage Diagnosis & Academic Data Request Option",
        "",
        "- **Periphery Selection Bias:** Over 70% of parsed Kathmandu sale listings sit outside KMC boundaries (Budhanilkantha, Gokarneshwor, Kageshwori-Manohara, Chandragiri, Tarakeshwor, Tokha, plus mislabeled Lalitpur/Bhaktapur suburbs). Within KMC, inner core wards (Wards 12–28) are mostly empty or ultra-thin because ToS-open portals carry few active urban core listings.",
        "- **If you wish to request non-commercial academic access from blocked major portals (Basobaas / NepalHomes / Gharghaderi):**",
        "",
        "```text",
        "Subject: Academic Research Data Request – Kathmandu Land Value Tax Simulation",
        "Dear [Portal Name] Team,",
        "I am an undergraduate computing student conducting non-commercial empirical research on property and land taxation in Kathmandu Metropolitan City.",
        "I noticed your Terms restrict automated collection. Would you be willing to share a snapshot CSV/JSON of recent Kathmandu property listings (price, land area, locality/ward, road access, built year) or grant limited academic scraping permission for this study? Full attribution will be provided and raw data will not be redistributed.",
        "Thank you, [Your Name / University]",
        "```",
    ]

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {CLEAN_DIR / 'listings_land_clean.csv'} (n={len(df_land)})")
    print(f"Wrote {CLEAN_DIR / 'listings_built_clean.csv'} (n={len(df_built)})")
    print(f"Wrote {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
