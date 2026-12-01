# Phase 2 Audit Report — Cleaning, Deduplication & KMC 32-Ward Coverage

- **Run UTC:** `2026-12-01T07:16:58.519148+00:00`
- **Git Revision:** `57eb643` | **Random Seed:** `42` | **Python:** `3.11.2`
- **Canonical Raw Files Loaded:** `npb_kathmandu_raw_20261201.jsonl`, `indus_kathmandu_raw_20261201.jsonl`, `sorealestate_raw_20261201.jsonl`, `gharjagganepal_raw_20261201.jsonl`, `1ropani_raw_20261201.jsonl`
- **Note on RS Housing:** `rshousing.com.np` failed on 2026-12-01 (`ConnectionResetError 10054`), contributing `0` records.

## 1. Filtering & Deduplication Waterfall (Before / After Counts)

| Source | A: Raw Loaded | B: Dropped Rent | After Rent | C: Dropped Non-Parcel/Unclear | After Parcel Filter | D: Land | D: Built | E: Outside KMC | E: Unknown Loc | E: In KMC (Ward 1–32) | E: In KMC (Ward Ambig.) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `nepalpropertybazaar` | 752 | 693 | 59 | 2 | 57 | 42 | 15 | 39 | 0 | 18 | 0 |
| `induspropertynepal` | 422 | 61 | 361 | 0 | 361 | 89 | 272 | 300 | 2 | 6 | 53 |
| `sorealestate` | 118 | 4 | 114 | 1 | 113 | 75 | 38 | 102 | 0 | 10 | 1 |
| `gharjagganepal` | 57 | 11 | 46 | 1 | 45 | 34 | 11 | 43 | 0 | 2 | 0 |
| `1ropani` | 20 | 11 | 9 | 2 | 7 | 5 | 2 | 7 | 0 | 0 | 0 |
| **TOTAL** | **1369** | **780** | **589** | **6** | **583** | **245** | **338** | **491** | **2** | **36** | **54** |

### Step F: Deduplication Summary (KMC In-Scope Only)

| Dataset | Before Dedupe | Exact Removed | Fuzzy Removed (±5% area, ±3% price, same norm. locality) | Clean Final |
|---|---:|---:|---:|---:|
| `listings_land_clean` | 51 | 0 | 8 | **43** |
| `listings_built_clean` | 39 | 0 | 3 | **36** |
| **Combined KMC Clean** | **90** | **0** | **11** | **79** |

## 2. Listing Status, Age & Data Quality Summary

- **Land Clean (n=43):** status={'for_sale': 38, 'sold': 5} | age: median=280.0d (IQR 207.0–518.4d, n=43) | price_missing=3, area_missing=3, area_is_range=0, price_outlier=0, usable(for_sale+price+area)=33, usable(incl_sold)=37
- **Built Clean (n=36):** status={'for_sale': 24, 'sold': 12} | age: median=488.8d (IQR 281.4–938.5d, n=36) | price_missing=2, area_missing=2, area_is_range=0, price_outlier=0, usable(for_sale+price+area)=23, usable(incl_sold)=32
- **Combined KMC (n=79):** status={'for_sale': 62, 'sold': 17} | age: median=307.9d (IQR 217.9–570.8d, n=79) | price_missing=5, area_missing=5, area_is_range=0, price_outlier=0, usable(for_sale+price+area)=56, usable(incl_sold)=69

- **Built Attributes Completeness (n=36):** built_area_sqft=1, floors=26, building_age_years=8, road_width_ft=31

## 3. Full 32-Ward KMC Coverage Table

Thresholds: `EMPTY` (0 total), `THIN` (< 20 usable priced+area rows), `ADEQUATE` (>= 20 usable rows).

| Ward | Land Rows | Built Rows | Total Rows | Usable (Price+Area) | `coords` | `ward_only` | `locality_text` | Road Width Present | Status Flag |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Ward 01 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | THIN |
| Ward 02 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 03 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | THIN |
| Ward 04 | 0 | 2 | 2 | 1 | 2 | 0 | 0 | 2 | THIN |
| Ward 05 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 06 | 4 | 2 | 6 | 6 | 2 | 4 | 0 | 6 | THIN |
| Ward 07 | 1 | 2 | 3 | 1 | 2 | 1 | 0 | 2 | THIN |
| Ward 08 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 09 | 2 | 0 | 2 | 2 | 2 | 0 | 0 | 0 | THIN |
| Ward 10 | 1 | 5 | 6 | 6 | 2 | 3 | 1 | 6 | THIN |
| Ward 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 13 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | THIN |
| Ward 14 | 1 | 3 | 4 | 3 | 2 | 1 | 1 | 2 | THIN |
| Ward 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 16 | 0 | 1 | 1 | 1 | 1 | 0 | 0 | 1 | THIN |
| Ward 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 19 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 21 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 22 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | THIN |
| Ward 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 25 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 26 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 27 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 28 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | EMPTY |
| Ward 29 | 0 | 2 | 2 | 2 | 1 | 0 | 1 | 2 | THIN |
| Ward 30 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | THIN |
| Ward 31 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 1 | THIN |
| Ward 32 | 1 | 3 | 4 | 3 | 1 | 1 | 2 | 3 | THIN |
| *Ward Ambiguous (in KMC)* | 28 | 15 | 43 | 39 | 0 | 0 | 43 | 11 | AMBIGUOUS |

- **Empty Wards (17/32):** [2, 5, 8, 11, 12, 15, 17, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28]
- **Thin Wards (<20 usable, 15/32):** [1, 3, 4, 6, 7, 9, 10, 13, 14, 16, 22, 29, 30, 31, 32]

## 4. Flagged Price Outliers & Edge Cases for Manual Inspection

- **Price outliers (`< 5 Lakh` or `> 5 Crore` per aana):** None flagged.
- **Ward-text vs locality conflict (check by hand):** 4 listings (`sorealestate:3135`, `sorealestate:3133`, `sorealestate:3128`, `sorealestate:3126`) state `Gongabu, Kathmandu-6` / `Ward No. 6, KMC` in portal copy, whereas KMC Ward 6 is Boudha and Gongabu lies in KMC Ward 26 / Tokha (likely old Gongabu VDC Ward 6 confusion).
- **Ambiguous Pepsicola rows (`in_kmc_ward_ambiguous`):** 33 of 43 ambiguous rows are tagged `Pepsicola` / `Pepsicola planning` without coordinates or ward number (spans KMC Ward 32 and Kageshwori-Manohara).

## 5. Provisional KMC Asking Price Sanity Check (Non-Weighted, Unadjusted Asking Prices)

> **Caution:** Sample sizes per ward are far below the minimum threshold (0/32 wards have >= 20 rows). These medians/IQRs are strictly a Phase 2 data-sanity check — NOT Phase 5 estimates.

| Subset | Usable `n` | Median (NPR / Aana) | IQR (NPR / Aana) | Min – Max (NPR / Aana) |
|---|---:|---:|---:|---:|
| Land-only (all KMC incl. ward-ambiguous) | 40 | 6,500,000 | 5,800,000 – 7,625,000 | 1,800,000 – 11,000,000 |
| Land-only (KMC Ward 1–32 resolved) | 13 | 7,500,000 | 6,500,000 – 8,500,000 | 1,800,000 – 11,000,000 |
| Built total price / land aana (all KMC, incl. building!) | 32 | 9,545,455 | 8,107,143 – 11,882,857 | 7,000,000 – 28,000,000 |
| Built total price / land aana (KMC Ward 1–32 resolved) | 17 | 9,000,000 | 8,285,714 – 11,666,667 | 7,142,857 – 15,714,286 |

## 6. Coverage Diagnosis & Academic Data Request Option

- **Periphery Selection Bias:** Over 70% of parsed Kathmandu sale listings sit outside KMC boundaries (Budhanilkantha, Gokarneshwor, Kageshwori-Manohara, Chandragiri, Tarakeshwor, Tokha, plus mislabeled Lalitpur/Bhaktapur suburbs). Within KMC, inner core wards (Wards 12–28) are mostly empty or ultra-thin because ToS-open portals carry few active urban core listings.
- **If you wish to request non-commercial academic access from blocked major portals (Basobaas / NepalHomes / Gharghaderi):**

```text
Subject: Academic Research Data Request – Kathmandu Land Value Tax Simulation
Dear [Portal Name] Team,
I am an undergraduate computing student conducting non-commercial empirical research on property and land taxation in Kathmandu Metropolitan City.
I noticed your Terms restrict automated collection. Would you be willing to share a snapshot CSV/JSON of recent Kathmandu property listings (price, land area, locality/ward, road access, built year) or grant limited academic scraping permission for this study? Full attribution will be provided and raw data will not be redistributed.
Thank you, [Your Name / University]
```