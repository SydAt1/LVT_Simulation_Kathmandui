"""
Fetch and build Kathmandu Metropolitan City (KMC) 32-ward GeoJSON boundary file
from the Nepal Survey Department administrative ward shapefile hosted at:
https://github.com/SaugatPdl/nepal-administrative-boundary-shapefiles

Reprojects from Nepal_MUTM_Central_84_Everest_1830 to WGS84 (EPSG:4326),
validates all 32 KMC wards (1..32) and exports:
  - data/reference/kmc_wards.geojson
  - data/reference/valley_other_wards.geojson (non-KMC Kathmandu, Lalitpur, Bhaktapur)
"""
from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pyproj
import requests
import shapefile
from shapely.geometry import mapping, shape
from shapely.ops import transform

ROOT = Path(__file__).resolve().parent.parent
OUT_KMC = ROOT / "data" / "reference" / "kmc_wards.geojson"
OUT_VALLEY = ROOT / "data" / "reference" / "valley_other_wards.geojson"

BASE_RAW = (
    "https://github.com/SaugatPdl/nepal-administrative-boundary-shapefiles/raw/main/Ward"
)
SHP_URL = f"{BASE_RAW}/5_NepalWards.shp"
DBF_URL = f"{BASE_RAW}/5_NepalWards.dbf"
SHX_URL = f"{BASE_RAW}/5_NepalWards.shx"
PRJ_URL = f"{BASE_RAW}/5_NepalWards.prj"


def main() -> None:
    print("Downloading official Nepal ward shapefile components (shp, dbf, shx, prj)...")
    headers = {"User-Agent": "KMC-LVT-Research/1.0"}
    shp_bytes = requests.get(SHP_URL, headers=headers, timeout=120).content
    dbf_bytes = requests.get(DBF_URL, headers=headers, timeout=60).content
    shx_bytes = requests.get(SHX_URL, headers=headers, timeout=30).content
    prj_text = requests.get(PRJ_URL, headers=headers, timeout=30).text

    src_crs = pyproj.CRS.from_wkt(prj_text)
    dst_crs = pyproj.CRS.from_epsg(4326)
    transformer = pyproj.Transformer.from_crs(src_crs, dst_crs, always_xy=True)

    sf = shapefile.Reader(
        shp=io.BytesIO(shp_bytes),
        dbf=io.BytesIO(dbf_bytes),
        shx=io.BytesIO(shx_bytes),
    )

    kmc_features = []
    valley_other_features = []
    fetched_at = datetime.now(timezone.utc).isoformat()

    for sr in sf.iterShapeRecords():
        rec = sr.record.as_dict()
        dist = str(rec.get("DISTRICT", "")).strip().upper()
        if dist not in {"KATHMANDU", "LALITPUR", "BHAKTAPUR"}:
            continue

        muni = str(rec.get("GaPa_NaPa", "")).strip()
        type_gn = str(rec.get("Type_GN", "")).strip()
        ward_no = int(rec.get("NEW_WARD_N"))

        geom_mutm = shape(sr.shape.__geo_interface__)
        geom_wgs = transform(transformer.transform, geom_mutm)
        if not geom_wgs.is_valid:
            geom_wgs = geom_wgs.buffer(0)
        assert geom_wgs.is_valid and not geom_wgs.is_empty

        is_kmc = dist == "KATHMANDU" and muni.lower() == "kathmandu"
        if is_kmc:
            minx, miny, maxx, maxy = geom_wgs.bounds
            assert 85.20 <= minx <= maxx <= 85.45, f"Ward {ward_no} lon bounds unexpected: {geom_wgs.bounds}"
            assert 27.60 <= miny <= maxy <= 27.80, f"Ward {ward_no} lat bounds unexpected: {geom_wgs.bounds}"
            kmc_features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "ward_no": ward_no,
                        "ward_name": f"Kathmandu-{ward_no:02d}",
                        "municipality": "Kathmandu Metropolitan City",
                        "district": "Kathmandu",
                        "ddgnww": int(rec.get("DDGNWW") or 0),
                        "area_sqkm": round(float(rec.get("Area_SQKM") or 0.0), 6),
                        "centroid_lon": round(geom_wgs.centroid.x, 6),
                        "centroid_lat": round(geom_wgs.centroid.y, 6),
                    },
                    "geometry": mapping(geom_wgs),
                }
            )
        else:
            valley_other_features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "district": dist.title(),
                        "municipality": muni,
                        "type_gn": type_gn,
                        "ward_no": ward_no,
                        "ward_name": f"{muni}-{ward_no:02d}",
                        "area_sqkm": round(float(rec.get("Area_SQKM") or 0.0), 6),
                    },
                    "geometry": mapping(geom_wgs),
                }
            )

    kmc_features.sort(key=lambda f: f["properties"]["ward_no"])
    ward_nums = [f["properties"]["ward_no"] for f in kmc_features]
    assert ward_nums == list(range(1, 33)), f"Expected 1..32, got {ward_nums}"

    total_area_sqkm = sum(f["properties"]["area_sqkm"] for f in kmc_features)

    OUT_KMC.parent.mkdir(parents=True, exist_ok=True)
    OUT_KMC.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "metadata": {
                    "source": SHP_URL,
                    "source_crs": "Nepal_MUTM_Central_84_Everest_1830",
                    "output_crs": "EPSG:4326",
                    "fetched_at_utc": fetched_at,
                    "ward_count": len(kmc_features),
                    "total_area_sqkm": round(total_area_sqkm, 4),
                },
                "features": kmc_features,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    OUT_VALLEY.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "metadata": {
                    "source": SHP_URL,
                    "fetched_at_utc": fetched_at,
                    "feature_count": len(valley_other_features),
                },
                "features": valley_other_features,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Verified 32/32 KMC wards (total area {total_area_sqkm:.2f} sq km) -> {OUT_KMC}")
    print(f"Saved {len(valley_other_features)} other Valley wards -> {OUT_VALLEY}")


if __name__ == "__main__":
    main()
