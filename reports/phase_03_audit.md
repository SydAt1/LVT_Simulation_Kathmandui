# Phase 3 Audit Report — Official KMC Economic Act & Schedule 4 Land Rates

- **Run UTC:** `2026-12-01T07:29:57.432122+00:00`
- **Git Revision:** `491d996` | **Random Seed:** `42` | **Python:** `3.11.2`
- **Primary Enacted Source:** `kmc_economic_act_2082.pdf` (*Kathmandu Metropolitan City Economic Act, 2082*, FY 2082/83, 82 pp., downloaded from `files.kathmandu.gov.np`).
- **Cross-Check Source:** `kmc_economic_act_2083_bill.pdf` (*KMC Financial Bill, 2083*, FY 2083/84, 85 pp.).
  - **Exact Diff (Act 2082 vs Bill 2083):** Schedules 1, 2, 3, 4 Notes, and 5 are **100% rate-identical**. In Schedule 4, all 178 numeric land rates in Act 2082 are unchanged in Bill 2083; Bill 2083 adds 1 single road row in Ward 15 (`SN 166`: Sitapaila Chowk to Ward 16 border Ring Road = Rs. 25,00,000 / aana).

## 1. Key Legal Provisions Verified (Enacted Act 2082, Sections 2–3)

- **Section 2(1) — Property Tax (`सम्पत्ति कर`, Revenue Code `11313`):** Levied on *house-and-land* (`घरजग्गा`) using Schedule 1 slabs, Schedule 2 building rates, Schedule 3 straight-line depreciation, and Schedule 4 land rates per aana (31.79 sq m).
- **Section 3 — Land Tax (`भूमिकर / मालपोत`, Revenue Code `11314`):** Levied on land **excluded** from Section 2 property tax (i.e. vacant plots without a house) at flat Schedule 5 rates of **Rs. 20–70 per aana** (Rs. 40 unclassified). *Crucial for Scenario 0 vs LVT modeling.*
- **Section 2(3):** Multiple properties owned by one taxpayer across KMC wards are aggregated under progressive Schedule 1 slabs.
- **Section 2(7):** Parcels touching multiple roads are valued using the **higher-rated road**.
- **Section 2(9), (11), (16):** 10% property tax discount for hotels/resorts/cinemas; 2-year exemption during approved construction; 50% discount for certified poor households.

## 2. Verified Tax Slabs, Building Valuation & Straight-Line Depreciation

- **Schedule 1 (Section 2(ka), Code `11313`):** 9 progressive slabs from **0.010%** (first Rs. 1 Cr = Rs. 1,000) up to **0.600%** (above Rs. 10 Cr; cumulative tax at Rs. 10 Cr = **Rs. 1,74,500**). Exported to `data/reference/kmc_schedule1_property_tax_slabs.csv`.
- **Schedules 2 & 3 (Section 2(kha)–(ga)):** Confirmed straight-line depreciation formula $V_b = \text{area} \times \text{rate} \times (1 - d \cdot \min(t, T))$ with non-zero residual floors:
  - **RCC Frame (SN 6):** Rs. 2,600/sq ft, `d = 1.5%/yr`, `T = 50 yrs`, residual floor **25%**.
  - **Steel Structure (SN 5):** Rs. 2,400/sq ft, `d = 2.0%/yr`, `T = 35 yrs`, residual floor **30%**.
  - **Baked Brick in Cement (SN 4):** Rs. 2,300/sq ft, `d = 1.5%/yr`, `T = 50 yrs`, residual floor **25%**.
  - **Prefab / Godown / Truss (SN 3):** Rs. 1,800/sq ft, `d = 3.0%/yr`, `T = 25 yrs`, residual floor **25%**.
  - **Baked Brick/Stone in Mud (SN 2):** Rs. 1,800/sq ft, `d = 2.0%/yr`, `T = 35 yrs`, residual floor **30%**.
  - **Unbaked Inner / Baked Outer Brick in Mud & Wood (SN 1):** Rs. 1,500/sq ft, `d = 3.0%/yr`, `T = 25 yrs`, residual floor **25%**.
  - Exported to `data/reference/kmc_schedule2_3_building_valuation.csv`.

## 3. Schedule 4 Land Rate Parsing Waterfall (Pages 13–23)

- **Raw table rows read (`pp. 13–23`, excl. 2 end-note tables):** `211`
- **Header rows skipped:** `16`
- **Section subheader divider rows skipped (e.g. SN 91 intro, Ward 6/7 fallback headers):** `4`
- **Multi-rate cells split into sub-rows (`SN 12(a)/(b)` & `SN 90(a)/(b)`):** `2` (+2 rows)
- **Final Schedule 4 rows exported (`kmc_schedule4_land_rates.csv`):** **`193`** (`178` with exact integer NPR/aana rate; `15` subsidiary-discount pointer/rule rows).

### Rate Distribution by Malpot / Jurisdiction Zone (Numeric Rows)

| Malpot Zone | Rows | Min (NPR/Aana) | Median (NPR/Aana) | Max (NPR/Aana) |
|---|---:|---:|---:|---:|
| `chabahil` | 46 | 500,000 | 1,500,000 | 3,000,000 |
| `chamati_housing` | 4 | 750,000 | 950,000 | 1,300,000 |
| `dillibazar` | 92 | 400,000 | 2,400,000 | 5,000,000 |
| `kalanki` | 32 | 400,000 | 1,500,000 | 2,500,000 |
| `land_pooling_projects` | 4 | 1,500,000 | 1,800,000 | 2,200,000 |

### Rate Distribution by Access Type

| Access Type | Total Rows | Priced Rows | Min (NPR/Aana) | Median (NPR/Aana) | Max (NPR/Aana) |
|---|---:|---:|---:|---:|---:|
| `goreto_footpath` | 3 | 3 | 700,000 | 900,000 | 950,000 |
| `land_class_fallback` | 14 | 14 | 400,000 | 1,050,000 | 2,400,000 |
| `main_road` | 128 | 128 | 500,000 | 2,200,000 | 5,000,000 |
| `no_road` | 5 | 4 | 400,000 | 625,000 | 700,000 |
| `planned_road_width` | 20 | 20 | 750,000 | 1,400,000 | 2,200,000 |
| `subsidiary_discount_rule` | 14 | 0 | — | — | — |
| `subsidiary_pitched` | 5 | 5 | 1,100,000 | 1,300,000 | 1,300,000 |
| `unlisted_main_road_fallback` | 1 | 1 | 2,000,000 | 2,000,000 | 2,000,000 |
| `unpaved_motorable` | 3 | 3 | 1,200,000 | 1,200,000 | 1,300,000 |

### Schedule 4 End-Notes Subsidiary Road Discounts (p. 23)

| Connectivity | Road Type | Discount | Multiplier |
|---|---|---:|---:|
| **Note (क): Pass-Through** | Subsidiary pitched motor road | 10% | 0.90× |
| **Note (क): Pass-Through** | Unpaved motorable road | 20% | 0.80× |
| **Note (क): Pass-Through** | Footpath (*goreto*) | 30% | 0.70× |
| **Note (ख): Dead-End** | Subsidiary pitched motor road | 20% | 0.80× |
| **Note (ख): Dead-End** | Unpaved motorable road | 30% | 0.70× |
| **Note (ख): Dead-End** | Footpath / under-house / courtyard | 40% | 0.60× |

## 4. Statutory Anomalies & Typos Found in KMC's Published Act (For Manual Verification)

1. **Ward 13 Heading Misprint (p. 21):** Heading `(ख)` above SN 145–155 prints `काठमाडौँ महानगरपालिका १४ अन्तर्गत` (*Ward 14*), duplicating heading `(ग)` on p. 22. The roads (Kalimati, Tahachal, Ravibhawan, Soltimode, Bafal) and SN 150 (`का.म.पा. १३ नं. को स्युचाटार सिमानासम्म`) confirm this section is **Ward 13**. Recorded as `ward_scope = 13` with the Act's literal misprint noted in `ward_note`.
2. **Non-Monotonic Road Width Rates in Gopikrishna Nagar (p. 20, SN 112–115):** Statutory rates print `>8m` = Rs. 17L, **`6–8m` = Rs. 13L**, `4–6m` = Rs. 17L, `<=4m` = Rs. 15L. Kept **as printed** in the Act (never silently altered) and flagged for inspection.
3. **Self-Referencing Subsidiary Rule (p. 19, SN 89):** Text prints `सि.नं. ८९ को सहायक बाटोमा...` (referencing SN 89 itself rather than SN 88, Jadibuti–Balkumari–Narephat). Kept verbatim and flagged.
4. **Dilli Bazar Malpot Multi-Ward Corridors (SN 1–97):** Unlike Chabahil (Wards 6–7) and Kalanki (Wards 13–15), Dilli Bazar Schedule 4 lists arterial corridors by landmark/street names without explicit ward columns. Do **not** match listings to Schedule 4 by ward alone; in Phase 5/7, match by corridor + road access class or fall back transparently to zone/ward medians.
5. **Scale Check (Official vs Market Preview):** KMC Schedule 4 assessed rates span **Rs. 400,000** to **Rs. 5,000,000 / aana** (overall median **Rs. 1,800,000 / aana**; top Rs. 50.0 Lakh/aana on core commercial corridors: New Road, Thamel, Durbar Marg, Putalisadak, Jamal, Ratnapark–Sundhara; Rs. 28–32 Lakh/aana on Ring Road & Araniko/Baneshwor corridors) — roughly **3× to 4× below** Phase 2 KMC market asking medians (~Rs. 65–75 Lakh / aana).
