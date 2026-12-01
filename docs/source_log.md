# Source Log

All external portals, boundary datasets, and official documents audited or ingested by the project.

## 1. Real Estate Listing Portals (ToS & `robots.txt` Audit — 2026-12-01)

| Portal | `robots.txt` | Terms / Policy Checked | Key Clause / Finding | Decision |
|---|---|---|---|---|
| **Nepal Property Bazaar** (`nepalpropertybazaar.com`) | Allows `/`, disallows `/wp-admin/` | `/terms-and-conditions/` (§3.1) | Permits personal, non-commercial use; prohibits republication/distribution without permission. Public WP REST API (`/wp-json/wp/v2/properties`) available. | **COLLECT** (keep `data/raw/` local & gitignored per §3.1) |
| **RS Housing** (`rshousing.com.np`) | `Disallow:` (open) | `/page/terms-conditions` | Contains privacy policy text; no clause prohibiting automated viewing or scraping found. | **ATTEMPTED — FAILED** (`ConnectionResetError(10054)` on `/properties` on 2026-12-01; 0 records collected) |
| **Ghar Jagga Nepal** (`gharjagganepal.com`) | `Disallow:` (open), Yoast sitemap | `/terms-and-conditions/` & `/terms-and-conditions-2/` | Placeholder text (`ENTER YOUR SITE TERMS AND CONDITIONS HERE`); no scraping ban found. | **COLLECT** (polite crawl) |
| **One Ropani** (`1ropani.com`) | Allows `/`, disallows `/api/` | `/privacy` (no `/terms` page; 404) | No published ToS prohibiting automated collection; public sitemap + HTML/JSON-LD. | **COLLECT** (polite crawl; non-`/api/`) |
| **Indus Property Nepal** (`induspropertynepal.com`) | Allows `/`, disallows `/wp-admin/` | `/terms-and-conditions/` & `/privacy/` | Both legal pages contain placeholder *Lorem ipsum* text (no scraping/copying ban). Public WP REST API (`/wp-json/wp/v2/properties`, 1,732 total; 421 Kathmandu). | **COLLECT** (polite WP REST API) |
| **SO Real Estate** (`sorealestate.com.np`) | `Disallow:` (open) | None published | No ToS/policy pages published. Public WP REST API (`/wp-json/wp/v2/property`, 118 total). | **COLLECT** (polite WP REST API) |
| **Gharghaderi** (`gharghaderi.com`) | Open | `/terms-of-use/` | Explicitly prohibits *"any automated software to view the Services without consent"* and copying data. | **SKIP** (ToS prohibits) |
| **Housing Nepal** (`housingnepal.com`) | Open (listings) | `/terms_and_conditions` | Explicitly prohibits *"automated software"* and *"attempt[ing] to copy our data"* without consent. | **SKIP** (ToS prohibits) |
| **Eproperty Nepal** (`epropertynepal.com`) | Open | `/terms-condition` | Explicitly prohibits *"copy, distribute, download"* or reproducing site content. | **SKIP** (ToS prohibits) |
| **Gharbazar** (`gharbazar.com`) | Open | `/terms` | *"Images and information used in this website is strictly prohibited to copy or reproduce in any way."* | **SKIP** (ToS prohibits) |
| **Basobaas** (`basobaas.com`) | Allows `/` | `/page/listing-policy` §5(b) | Explicitly bans *"automated means of scraping or data extraction"*. | **SKIP** (ToS prohibits) |
| **99Aana** (`99aana.com`) | Open | `/terms-conditions/` | Explicitly bans *"any software to automatically download or/and extract ... listing from 99aana.com database"*. | **SKIP** (ToS prohibits) |
| **Real Estate In Nepal** (`realestateinnepal.com`) | Open | `/terms/` | *"Users are prohibited from copying, modifying, or distributing any content without prior written consent."* | **SKIP** (ToS prohibits) |
| **Ayola Real Estate** (`ayolarealestate.com.np`) | 404 | `/terms-conditions` | Prohibits reproduction of site material. | **SKIP** (ToS prohibits) |
| **Nepal Home Search** (`nepalhomesearch.com`) | Allows `/` (disallows `/wp-admin/`) | `/terms-of-service/` | Explicitly prohibits *"Copy, scrape, reproduce, or commercially exploit website content without permission"*. | **SKIP** (ToS prohibits) |
| **Aafnai Ghar** (`aafnaighar.com`) | Allows `/` (disallows `/wp-admin/`) | `/terms-and-conditions/` (§4.2) | Explicitly prohibits *"Republish, reproduce, or redistribute content ... without permission"*. | **SKIP** (ToS prohibits) |
| **MLS Nepal** (`mlsnepal.com`) | `Allow: /` | `/terms` | Explicitly prohibits *"scrape data without permission"*. | **SKIP** (ToS prohibits) |
| **Charkilla** (`charkilla.com`) | Allows `/`, disallows `/api/` | `/terms` (§4) | Explicitly prohibits *"Scraping, copying, or reproducing listings"* and *"automated bots or scripts to extract data"*. | **SKIP** (ToS prohibits) |
| **Ghar Jagga Bazar** (`gharjaggabazar.com`) | 404 | `/page/copy-right-policy/` | Strictly prohibits copying or reproducing text/layout/pictures. | **SKIP** (ToS prohibits) |
| **NepalNiwas** (`nepalniwas.com`) | Allows `/`, disallows `/api` | `/terms` | Restrictive ToS on platform content & prohibited activities. | **SKIP** (ToS restricts) |
| **Kantipur Real Estate** (`kantipurrealestate.com`) | `Disallow:` (open) | `/terms-and-conditions` HTTP 500 | Sitemap/properties/terms returned HTTP 500 or 0 extractable property links. | **SKIP** (HTTP 500 / unusable) |
| **Ghar Bikri Kendra** (`gharbikrikendra.com`) | `Disallow:` (open) | 404 | Sitemap and WP API returned HTTP 404. | **SKIP** (404 / unusable) |
| **SmartD Estate** (`smartdestate.com`) | Open | `/terms-conditions/` | 0 product listings in WP API (`X-WP-Total: 0`). | **SKIP** (Empty catalog) |
| **Mero Property** (`meroproperty.com`) | 404 | `/terms` | No XML sitemap and `/sell/land-for-sale` redirect loop; deferred. | **SKIP** (Unusable structure) |
| **Jagga Nepal** (`jagganepal.com`) | `Disallow: /` | None found | `robots.txt` disallows all crawling (`Disallow: /`). | **SKIP** (`robots.txt` disallows) |
| **Ghar Sansar Nepal** (`gharsansarnepal.com`) | Open | 500 Internal Server Error | Homepage returned HTTP 500 during audit. | **SKIP** (HTTP 500) |
| **Real Estate Nepal** (`realestatenepal.com`) | Disallows specific bots | Timed out | Homepage timed out during audit. | **SKIP** (Timeout) |
| **Hamrobazaar** (`hamrobazaar.com`) | Allows `/detail/`, disallows `/api/` | `/terms` (Seller Program Terms only) | References general Platform Terms not retrieved in full; unverified. | **SKIP** (Pending ToS verification / permission) |
| **NepalHomes** (`nepalhomes.com`) | JS SPA shell | JS-rendered SPA | Client-rendered React app; ToS text not verified without browser. | **SKIP** (Pending ToS verification / permission) |
| **Lalpurja Nepal** (`lalpurjanepal.com.np`) | Cloudflare Content-Signal | JS-rendered SPA | Client-rendered; ToS text not verified without browser. | **SKIP** (Pending ToS verification / permission) |

## 2. Geospatial & Reference Sources

| Dataset | Source | URL | Date Verified | Notes |
|---|---|---|---|---|
| **KMC 32-Ward Boundaries** | Nepal Survey Department administrative ward shapefile (`SaugatPdl/nepal-administrative-boundary-shapefiles`) | `https://github.com/SaugatPdl/nepal-administrative-boundary-shapefiles/raw/main/Ward/5_NepalWards.shp` | 2026-12-01 | Reprojected from `Nepal_MUTM_Central_84_Everest_1830` to WGS84 (`EPSG:4326`) into `data/reference/kmc_wards.geojson` (32/32 KMC wards, 49.45 sq km) and `data/reference/valley_other_wards.geojson` (215 non-KMC Kathmandu Valley wards). |
| **KMC Official Ward Locality List** | Kathmandu Metropolitan City Official Portal | `https://kathmandu.gov.np` | 2026-12-01 | Ward office localities for Wards 1–32 used as anchor entries in `data/reference/kmc_localities_lookup.csv`. |

## 3. Official KMC Legal & Fiscal Sources (Phase 3)

| Document | Authority | Official URL | Date Verified | Notes |
|---|---|---|---|---|
| **KMC Economic Act, 2082 (`आर्थिक ऐन, २०८२`, FY 2082/83)** | Kathmandu Metropolitan City (Municipal Assembly) | `https://files.kathmandu.gov.np/uploads/law/2025/07/%E0%A4%86%E0%A4%B0%E0%A5%8D%E0%A4%A5%E0%A4%BF%E0%A4%95-%E0%A4%90%E0%A4%A8-%E0%A5%A8%E0%A5%A6%E0%A5%AE%E0%A5%A8.pdf` (notice: `https://kathmandu.gov.np/np/notices/economic-act-2082-of-kathmandu-metropolitan-city`) | 2026-12-01 | Enacted law (82 pp., Preeti-encoded PDF). Primary source for Sections 2–3 and Schedules 1–5 (`data/raw/official/kmc_economic_act_2082.pdf`). |
| **KMC Financial Bill, 2083 (`आर्थिक विधेयक, २०८३`, FY 2083/84)** | Kathmandu Metropolitan City | `https://files.kathmandu.gov.np/uploads/medias/972eddda919c4cb9989f3dac4a76a2b4.pdf` (notice: `https://kathmandu.gov.np/en/notices/financial-bill-2083-formulated-to-implement-the-financial-proposals-of-kathmandu-metropolitan-city`) | 2026-12-01 | Cross-check (85 pp.). Schedules 1, 2, 3, 4 Notes, 5, and all 178 Schedule 4 numeric rates are identical to Enacted Act 2082; adds 1 road row in Ward 15 (SN 166 Ring Road = Rs. 25,00,000/aana). |
