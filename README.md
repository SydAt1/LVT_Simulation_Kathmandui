# Land Value Tax (LVT) Simulation for Kathmandu Metropolitan City (KMC)

Empirical policy simulation evaluating how transitioning from Kathmandu Metropolitan City's administratively assessed land values (Schedule 4) to estimated market land values changes the spatial and property-type distribution of a hypothetical land-only tax across KMC Wards 1–32.

> **Policy Note:** A pure Land Value Tax (LVT) is a hypothetical policy for research purposes and is not assumed to be legally available to KMC under current Nepali law.

## Project Structure

- `data/raw/` — Untouched raw portal dumps and downloads (gitignored; never overwritten).
- `data/reference/` — Authoritative KMC 32-ward GeoJSON (`kmc_wards.geojson`), locality-to-ward lookup, and official KMC schedules/revenue tables (Phase 3–4).
- `data/clean/` — Script-generated cleaned and deduplicated datasets (`listings_land_clean.*`, `listings_built_clean.*`, `duplicates_removed.csv`).
- `data/synthetic/` — Representative synthetic parcel stock (Phase 6+, always explicitly labeled `synthetic`).
- `scripts/` — Numbered, deterministic Python pipeline scripts (`SEED = 42`).
- `docs/` — `source_log.md`, `decision_log.md`, `data_dictionary.md`.
- `reports/` — Concise audit reports at the end of every phase (`phase_01_audit.md`, `phase_02_audit.md`, ...).

## Workflow Phases

1. **Phase 1:** Scraping & listing plan, ToS audit, schema, and reproducibility setup *(Done)*
2. **Phase 2:** Clean & dedupe listings + 32-ward KMC coverage report *(In Progress)*
3. **Phase 3:** Parse KMC Schedule 4 land rates & building depreciation rules from the KMC Economic Act
4. **Phase 4:** Reconcile KMC actual revenue series and lock target fiscal year & tax heading
5. **Phase 5:** Market price estimates by spatial zone/ward with IQR & bootstrap CIs
6. **Phase 6:** Representative properties and population weights
7. **Phase 7:** Scenarios 0, A, B, C (haircuts 10%, 20%, 30%) with revenue-neutral rates
8. **Phase 8:** Capitalization and weighting sensitivities
9. **Phase 9:** Distributional analysis and limitations
