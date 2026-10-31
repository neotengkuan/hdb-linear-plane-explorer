"""Check every HDB block against the land boundary of each popular primary school, the way MOE has measured the 1 km
rule since the 2022 Primary 1 Registration Exercise: the shortest distance from the school's land boundary to the
block's building outline. Compares it with the current flag (a 1 km circle around the school's point).

MOE does not publish the school boundaries, so they are built from two open datasets (download them from data.gov.sg
into hdb_data/ first; both are GeoJSON):
    URA  "Master Plan 2019 Land Use layer"   every land parcel and its land use (LU_DESC)      about 166 MB
    HDB  "HDB Existing Building"             the outline of every HDB block, with BLK_NO        about 54 MB

    pip install shapely
    python hdb_school_boundary.py --landuse hdb_data/MasterPlan2019LandUselayer.geojson --buildings hdb_data/HDBExistingBuilding.geojson

Steps, block by block:
  1. The school's land: the EDUCATIONAL INSTITUTION parcel that CONTAINS the school's point (point-in-polygon); if none
     contains it, the nearest one within 60 m. Schools with no parcel keep their point (reported).
  2. The block's outline: the HDB building outline that CONTAINS the block's point (point-in-polygon); if none, the
     nearest within 30 m; otherwise the block's point is used (reported).
  3. The distance: the shortest distance between the outline and the school's land, in metres, for every popular school
     within 2.5 km. Band: within 1 km, 1-2 km, beyond 2 km (MOE's ballot priority bands).
  4. The comparison with the current flag (1 km circle around the school's point) and a sample of blocks near the edge
     to check by hand in OneMap SchoolQuery.

Inputs (from hdb_data/):
  hdb_block_lookup_from_V3F.csv    block, street_name, latitude, longitude (and the current school flag)
  mall_school_locations.csv        school positions worked out by check_block_lookup.py (kind == "school");
                                   or --schools your own CSV with columns name, lat, lon (e.g. every primary school)
Outputs (into hdb_data/):
  school_parcels.csv               each school: the parcel found, how it was found, its area, schools sharing it
  block_school_boundary.csv        each block: nearest school by boundary and by point, both distances, both flags, band
  onemap_check_sample.csv          blocks near the 1 km edge (and every block whose flag changes) to check in OneMap
Reads only; changes no other file. Distances use a flat-earth (equirectangular) projection centred on Singapore, which
is accurate to well under 1 m over these distances.
"""
import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import Point, shape

ap = argparse.ArgumentParser()
ap.add_argument("--landuse", required=True, help="URA Master Plan 2019 Land Use layer (GeoJSON)")
ap.add_argument("--buildings", required=True, help="HDB Existing Building (GeoJSON)")
ap.add_argument("--blocks", default="hdb_data/hdb_block_lookup_from_V3F.csv")
ap.add_argument("--schools", default="hdb_data/mall_school_locations.csv", help="CSV with name, lat, lon (kind column optional)")
ap.add_argument("--out", default="hdb_data")
ap.add_argument("--sample", type=int, default=60, help="edge blocks to list for the OneMap check")
a = ap.parse_args()
OUT = Path(a.out)

# ---------------------------------------------------------------- metres: flat projection centred on Singapore
LAT0, LON0, R = 1.3521, 103.8198, 6371008.8
KX, KY = R * math.cos(math.radians(LAT0)) * math.pi / 180, R * math.pi / 180


def to_m(lon, lat, z=None):
    return (np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY


def haversine_m(la1, lo1, la2, lo2):
    la1, lo1, la2, lo2 = map(np.radians, (la1, lo1, la2, lo2))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(h))


# ---------------------------------------------------------------- read GeoJSON (data.gov.sg puts attributes either as
# properties or inside an HTML "Description" table)
def prop(p, key):
    for k, v in p.items():
        if k.upper() == key:
            return v
    d = p.get("Description") or p.get("description") or ""
    m = re.search(rf"<th>\s*{key}\s*</th>\s*<td>(.*?)</td>", d, re.I | re.S)
    return m.group(1).strip() if m else None


def load(path, key, keep=None):
    feats = json.loads(Path(path).read_text(encoding="utf-8"))["features"]
    geoms, vals, bad = [], [], 0
    for f in feats:
        if not f.get("geometry"):
            continue
        v = prop(f.get("properties") or {}, key)
        if keep and (v is None or keep not in str(v).upper()):
            continue
        try:
            g = shapely.transform(shapely.force_2d(shape(f["geometry"])), lambda c: np.column_stack(to_m(c[:, 0], c[:, 1])))
            if not g.is_valid:
                g = g.buffer(0)
        except Exception:                                     # a broken shape in the file: skipped and counted
            bad += 1
            continue
        geoms.append(g)
        vals.append(v)
    if bad:
        print(f"  {bad} shapes could not be read and were skipped")
    return np.array(geoms, dtype=object), vals


print("Reading the land-use layer (educational institution parcels only) ...")
parcels, _ = load(a.landuse, "LU_DESC", keep="EDUCATIONAL")
print(f"  {len(parcels):,} educational-institution parcels")
print("Reading the HDB building outlines ...")
outlines, blk_no = load(a.buildings, "BLK_NO")
print(f"  {len(outlines):,} building outlines")

blocks = pd.read_csv(a.blocks, dtype={"postal_code": str})
nocoord = blocks["latitude"].isna() | blocks["longitude"].isna()
if nocoord.any():
    print(f"  {nocoord.sum()} blocks have no coordinates and are left out")
    blocks = blocks[~nocoord].reset_index(drop=True)
sch = pd.read_csv(a.schools)
if "kind" in sch:
    sch = sch[sch["kind"] == "school"]
sch = sch.dropna(subset=["lat", "lon"]).reset_index(drop=True)
print(f"{len(blocks):,} blocks, {len(sch)} schools")

# ---------------------------------------------------------------- 1. each school's land (point-in-polygon)
ptree = shapely.STRtree(parcels)
sx, sy = to_m(sch["lon"].values, sch["lat"].values)
spts = shapely.points(sx, sy)
land, how, area = [], [], []
for i, pt in enumerate(spts):
    hit = ptree.query(pt, predicate="within")             # parcels that contain the point
    if len(hit):
        j = hit[np.argmin([parcels[k].area for k in hit])]  # the smallest parcel that contains it
        land.append(parcels[j]); how.append("contains point")
    else:
        j = ptree.nearest(pt)
        d = parcels[j].distance(pt)
        if d <= 60:
            land.append(parcels[j]); how.append(f"nearest parcel, {d:.0f} m away")
        else:
            land.append(pt); how.append(f"no parcel within 60 m (nearest {d:.0f} m): point kept")
    area.append(land[-1].area / 1e4)
share = [", ".join(sch["name"][k] for k in range(len(sch)) if k != i and land[k].equals(land[i])) for i in range(len(sch))]
pd.DataFrame({"school": sch["name"], "lat": sch["lat"], "lon": sch["lon"], "parcel": how,
              "parcel_area_ha": np.round(area, 2), "shares_parcel_with": share}).to_csv(OUT / "school_parcels.csv", index=False)
print(f"  parcels: {sum(h == 'contains point' for h in how)} contain the school point, "
      f"{sum(h.startswith('nearest') for h in how)} nearest, {sum(h.startswith('no parcel') for h in how)} none (point kept); "
      f"{sum(1 for s in share if s)} schools share a parcel with another")

# ---------------------------------------------------------------- 2. each block's outline (point-in-polygon)
otree = shapely.STRtree(outlines)
bx, by = to_m(blocks["longitude"].values, blocks["latitude"].values)
bpts = shapely.points(bx, by)
geom, src, blkok = [], [], []
pairs = otree.query(bpts, predicate="within")             # [block index, outline index] where the outline contains the point
inside = dict(zip(pairs[0], pairs[1]))
for i, pt in enumerate(bpts):
    if i in inside:
        j = inside[i]; geom.append(outlines[j]); src.append("outline contains point")
    else:
        j = otree.nearest(pt)
        d = outlines[j].distance(pt)
        if d <= 30:
            geom.append(outlines[j]); src.append(f"nearest outline, {d:.0f} m")
        else:
            geom.append(pt); src.append("no outline: point used"); j = None
    blkok.append(None if j is None or blk_no[j] is None else str(blk_no[j]).strip().upper() == str(blocks["block"][i]).strip().upper())
geom = np.array(geom, dtype=object)

# ---------------------------------------------------------------- 3. distances: outline to school land, every school within 2.5 km
land = np.array(land, dtype=object)
ltree = shapely.STRtree(land)
bi, si = ltree.query(geom, predicate="dwithin", distance=2500)
dist = shapely.distance(geom[bi], land[si])
best = pd.DataFrame({"b": bi, "s": si, "m": dist}).sort_values("m").drop_duplicates("b").set_index("b")
nb = len(blocks)
bnd_m = np.full(nb, np.nan); bnd_s = np.array([None] * nb, dtype=object)
bnd_m[best.index] = best["m"].values
bnd_s[best.index] = sch["name"].values[best["s"].values]
# the point rule (as the current flag): haversine from the block's point to the school's point
P = haversine_m(blocks["latitude"].values[:, None], blocks["longitude"].values[:, None], sch["lat"].values[None, :], sch["lon"].values[None, :])
pt_m, pt_s = P.min(axis=1), sch["name"].values[P.argmin(axis=1)]

res = pd.DataFrame({
    "block": blocks["block"], "street_name": blocks["street_name"], "latitude": blocks["latitude"], "longitude": blocks["longitude"],
    "outline": src, "blk_no_matches": blkok,
    "nearest_school_by_boundary": bnd_s, "boundary_m": np.round(bnd_m, 1),
    "nearest_school_by_point": pt_s, "point_m": np.round(pt_m, 1),
})
res["flag_point_1km"] = (res["point_m"] <= 1000).astype(int)
res["flag_boundary_1km"] = (res["boundary_m"] <= 1000).fillna(False).astype(int)
res["band_boundary"] = np.where(res["boundary_m"] <= 1000, "within 1 km", np.where(res["boundary_m"] <= 2000, "1-2 km", "beyond 2 km"))
res["change"] = np.select([(res["flag_point_1km"] == 0) & (res["flag_boundary_1km"] == 1), (res["flag_point_1km"] == 1) & (res["flag_boundary_1km"] == 0)],
                          ["gains (boundary rule)", "loses (boundary rule)"], "")
if "within_1km_high_demand_primary_school_flag" in blocks:
    res["current_flag_in_lookup"] = blocks["within_1km_high_demand_primary_school_flag"]
res.to_csv(OUT / "block_school_boundary.csv", index=False)

# ---------------------------------------------------------------- 4. summary and the OneMap sample
print(f"\nOutlines: {sum(s == 'outline contains point' for s in src):,} found by point-in-polygon, "
      f"{sum(s.startswith('nearest') for s in src):,} nearest within 30 m, {sum(s.startswith('no outline') for s in src):,} none (point used)")
known = [x for x in blkok if x is not None]
if known:
    print(f"Block number of the outline matches the block: {sum(known):,} of {len(known):,}")
print(f"\nWithin 1 km of a popular school:  point rule {res['flag_point_1km'].sum():,} blocks;  boundary rule {res['flag_boundary_1km'].sum():,} blocks")
print(f"  gain under the boundary rule: {(res['change'] == 'gains (boundary rule)').sum():,};  lose: {(res['change'] == 'loses (boundary rule)').sum():,}")
print("Boundary bands: " + ", ".join(f"{k} {v:,}" for k, v in res["band_boundary"].value_counts().items()))
edge = res[(res["change"] != "") | res["boundary_m"].between(900, 1100)].copy()
edge["onemap_category"] = ""                                   # fill in by hand: within 1 km / 1-2 km / beyond 2 km
edge["school_checked"] = edge["nearest_school_by_boundary"]
take = pd.concat([edge[edge["change"] != ""], edge[edge["change"] == ""]]).drop_duplicates().head(a.sample)
take[["block", "street_name", "school_checked", "boundary_m", "point_m", "flag_point_1km", "flag_boundary_1km", "change", "onemap_category"]] \
    .to_csv(OUT / "onemap_check_sample.csv", index=False)
print(f"\nWritten: {OUT / 'school_parcels.csv'}, {OUT / 'block_school_boundary.csv'}")
print(f"OneMap check: {len(take)} blocks near the edge in {OUT / 'onemap_check_sample.csv'}: look each up in OneMap SchoolQuery,")
print("type the category it shows for that school into onemap_category, then count how often it agrees with flag_boundary_1km.")
