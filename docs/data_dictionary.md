# Data Dictionary

Canonical schema for `data/clean/listings_land_clean.*` and `data/clean/listings_built_clean.*` (and pre-filter `listings_all_kathmandu_parsed.csv`).

| Column | Type | Applies To | Description |
|---|---|---|---|
| `listing_id` | string | Both | Deterministic internal ID: `<source_site>:<source_listing_id>` |
| `source_site` | string | Both | Portal identifier (`nepalpropertybazaar`, `rshousing`, `gharjagganepal`, `1ropani`) |
| `source_listing_id` | string | Both | Native portal listing ID or URL slug |
| `source_url` | string | Both | Exact listing URL |
| `scrape_date` | string (ISO UTC) | Both | Timestamp when raw record was collected |
| `posted_date` | string (ISO) | Both | Original listing publication date (if provided; else `NULL`) |
| `modified_date` | string (ISO) | Both | Last updated date (if provided; else `NULL`) |
| `listing_age_days` | float | Both | Days between `posted_date` and `scrape_date` (`NULL` if date unavailable) |
| `listing_status` | string | Both | `for_sale` \| `sold` \| `unknown` |
| `property_class` | string | Both | `land` \| `built` |
| `property_type_raw` | string | Both | Raw portal category/type label |
| `raw_file_ref` | string | Both | Filename under `data/raw/listings/` containing raw source record |
| `title` | string | Both | Listing title |
| `district_raw` | string | Both | District/city string from portal |
| `municipality_parsed` | string | Both | Parsed municipality (`KMC`, `Budhanilkantha`, `Tokha`, etc., or `NULL`) |
| `kmc_status` | string | Both | `in_kmc` \| `in_kmc_ward_ambiguous` \| `outside_kmc` \| `unknown` |
| `ward_no` | int (nullable) | Both | KMC Ward number `1..32` (`NULL` if ambiguous/outside/unknown) |
| `locality_raw` | string | Both | Raw address / area / locality text |
| `locality_norm` | string | Both | Normalized lowercase locality token for matching/deduping |
| `road_name_raw` | string | Both | Street/marg name if mentioned in address or text (`NULL` if absent) |
| `lat` | float (nullable) | Both | Latitude (WGS84), validated for Kathmandu Valley bounds |
| `lon` | float (nullable) | Both | Longitude (WGS84), validated for Kathmandu Valley bounds |
| `location_precision` | string | Both | `coords` \| `ward_only` \| `locality_text` \| `unknown` |
| `location_match_method` | string | Both | Exact rule used (`pip_geojson`, `explicit_ward_text`, `locality_lookup`, etc.) |
| `price_raw` | string | Both | Raw price string from portal |
| `price_unit_raw` | string | Both | Raw price unit/postfix (`total`, `per_aana`, `per_ropani`, `per_sqft`, `unclear`) |
| `price_npr_total` | float (nullable) | Both | Total asking price in NPR (`NULL` if missing or per-unit without single area) |
| `price_per_aana_npr` | float (nullable) | Both | Implied or stated asking price per aana in NPR (`NULL` if missing/range/zero area) |
| `negotiable_flag` | bool | Both | `True` if listing states "negotiable" |
| `land_area_raw` | string | Both | Raw land area text |
| `land_area_aana` | float (nullable) | Both | Land area standardized to aana (`NULL` if missing or range) |
| `area_is_range` | bool | Both | `True` if listing specifies a plot size range (e.g. `"3 to 4.5 aana"`) |
| `road_width_ft` | float (nullable) | Both | Road access width in feet (`NULL` if missing) |
| `road_surface_raw` | string | Both | `pitched`/`blacktopped`, `gravel`, `soil`, `footpath`, or `missing` |
| `road_access_class` | string | Both | Standardized road class or `missing` (never guessed from ward alone) |
| `facing` | string | Both | Cardinal facing direction if stated (`NULL` if absent) |
| `built_area_sqft` | float (nullable) | Built | Total built-up floor area in sq ft (`NULL` if not stated) |
| `floors` | float (nullable) | Built | Number of storeys/floors (`NULL` if not stated) |
| `build_year_bs` | int (nullable) | Built | Construction year in Bikram Sambat (BS) if stated |
| `build_year_ad` | int (nullable) | Built | Construction year in AD if stated |
| `building_age_years` | float (nullable) | Built | Approximate building age in years as of BS 2083 / AD 2026 (`NULL` if unknown) |
| `structure_type` | string | Built | `rcc` \| `load_bearing` \| `other` \| `missing` |
| `price_missing_flag` | bool | Both | `True` if price is missing, zero, or "on call" |
| `area_missing_flag` | bool | Both | `True` if land area is missing, zero, or unparseable |
| `price_outlier_flag` | bool | Both | `True` if `price_per_aana_npr < 5e5` or `> 5e7` (flagged for review) |

---

## Official KMC Schedule 4 Land Rate Table (`data/reference/kmc_schedule4_land_rates.*`)

Parsed from Enacted KMC Economic Act 2082, Section 2(gha), Schedule 4 (pp. 13–23).

| Column | Type | Description |
|---|---|---|
| `schedule_row_id` | string | Unique row ID (`S4-1` … `S4-180`, `S4-12(a)/(b)`, `S4-80.1`, `S4-90(a)/(b)`, `S4-91.1..7`, `S4-LP.1..4`) |
| `serial_no` | string | Official serial number (or sub-item label for split/unnumbered rows) |
| `malpot_zone` | string | `dillibazar` \| `chabahil` \| `kalanki` \| `chamati_housing` \| `land_pooling_projects` |
| `ward_scope` | string | Explicit ward(s) from Schedule 4 heading/text (`6`, `7`, `6,7`, `13`, `14`, `15`, `32`, `dillibazar_multi_ward`, `dillibazar_zone`, `all_kmc_land_pooling`) |
| `access_type` | string | `main_road` \| `subsidiary_discount_rule` \| `subsidiary_pitched` \| `unpaved_motorable` \| `goreto_footpath` \| `no_road` \| `land_class_fallback` \| `planned_road_width` \| `unlisted_main_road_fallback` |
| `rate_per_aana_npr` | Int64 (nullable) | Statutory land value per aana (31.79 sq m) in NPR (`NULL` for pointer/rule rows referencing End-Notes (ka)/(kha)) |
| `road_description_ne` | string | Unicode Devanagari road/zone description converted from Preeti |
| `road_description_preeti` | string | Raw Preeti text extracted from PDF (for exact audit traceability) |
| `rate_note` | string | Rule note for pointer rows (e.g., Notes (ka)/(kha) discounts) |
| `ward_note` | string | Citation of heading/text source for `ward_scope` (including Act typos) |
| `source_page` | int | 1-indexed PDF page in `kmc_economic_act_2082.pdf` |
| `source_act` | string | Statutory citation (`KMC Economic Act 2082 (FY 2082/83)`) |
