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
