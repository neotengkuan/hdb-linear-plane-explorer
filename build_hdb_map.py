"""Build hdb_map.js for hdb-map.html: every HDB block with its resale transactions, placed at its coordinates, the
constituency each sale was in ON ITS DATE, and the boundary layers to draw over the blocks.

    pip install shapely          (already installed if you ran hdb_school_boundary.py)
    python get_map_layers.py     (once: downloads the boundary maps into hdb_data/)
    python build_hdb_map.py

Inputs (from hdb_data/):
  hdb_resale_all.csv                  every resale transaction (month, town, block, street_name, flat_type,
                                      storey_range, floor_area_sqm, resale_price)
  hdb_block_lookup_filled.csv         block, street_name, latitude, longitude, postal_code
    (or hdb_block_lookup_from_V3F.csv, the same fallback as hdb_location_model.py)
  hdb_master_geocoded_district_ura_FULL_V3F_MRT_HISTORICAL_REFINED_EDITED.csv   (optional, your V3F master)
                                      gives each block its district, market segment (region), URA planning area,
                                      URA region and subzone; its electoral_division is used as a cross-check
  MP2019_PlanningArea.geojson, MP2019_Region.geojson                URA Master Plan 2019 (drawn on the map)
  ElectoralBoundary2006/2011/2015/2020/2025.geojson                 ELD electoral divisions

Constituency at the sale date (like the dated MRT stations, malls and schools):
  each general election's boundaries apply from the first full month after its polling day, because a sale is
  recorded by month only:   GE2006 (6 May 2006) from Jun 2006 · GE2011 (7 May 2011) from Jun 2011 ·
  GE2015 (11 Sep 2015) from Oct 2015 · GE2020 (10 Jul 2020) from Aug 2020 · GE2025 (3 May 2025) from Jun 2025.
  Sales before Jun 2006 belong to the 2001 boundaries, which data.gov.sg does not publish: they are shown as
  "2001 boundaries not available" rather than given the 2006 constituency.
  Each block's constituency under each set of boundaries is found by POINT-IN-POLYGON (the division that contains the
  block's point; if none, the nearest within 200 m).

District, planning area, region, subzone: from the V3F master where the block is in it (the most common value over its
sales); blocks not in the master (built or first sold later) are placed by point-in-polygon on the URA maps, postal
districts from the postal code (URA's sector-to-district table). The script prints how often the two agree.
Market segment: URA's definition, the one URA uses for private homes, for every block: CCR = postal districts 9, 10,
11, the Downtown Core planning area and Sentosa; RCR = the rest of the Central Region; OCR = outside it. The master's
own segment column (CCR = every district 1-11) is a shorthand and is only compared, not used.

Output: hdb_map.js (window.HDB_MAP), plus hdb_sales/<YYYY-MM>.json, every transaction of each month (the page loads a
month when you pick it). HDB records a resale by month only: there is no day or time in the data.
Reads only; changes no other file.
"""
import glob
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape, mapping

OUT = Path("hdb_data")
SQFT = 10.7639
norm = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\s+", " ", regex=True)

GE = [(2006, "2006-06"), (2011, "2011-06"), (2015, "2015-10"), (2020, "2020-08"), (2025, "2025-06")]   # (year, first month)

# URA postal sector (first 2 digits of the postal code) -> postal district (used only for blocks not in the master)
SECTORS = {1: "01 02 03 04 05 06", 2: "07 08", 3: "14 15 16", 4: "09 10", 5: "11 12 13", 6: "17", 7: "18 19",
           8: "20 21", 9: "22 23", 10: "24 25 26 27", 11: "28 29 30", 12: "31 32 33", 13: "34 35 36 37",
           14: "38 39 40 41", 15: "42 43 44 45", 16: "46 47 48", 17: "49 50 81", 18: "51 52", 19: "53 54 55 82",
           20: "56 57", 21: "58 59", 22: "60 61 62 63 64", 23: "65 66 67 68", 24: "69 70 71", 25: "72 73",
           26: "77 78", 27: "75 76", 28: "79 80"}
SECTOR_TO_D = {s: d for d, ss in SECTORS.items() for s in ss.split()}


def prop(p, key):
    """data.gov.sg puts attributes either as properties or inside an HTML 'Description' table."""
    for k, v in p.items():
        if k.upper() == key:
            return v
    d = p.get("Description") or p.get("description") or ""
    m = re.search(rf"<th>\s*{key}\s*</th>\s*<td>(.*?)</td>", d, re.I | re.S)
    return m.group(1).strip() if m else None


def load(path, key, extra=()):
    feats = json.loads(Path(path).read_text(encoding="utf-8"))["features"]
    df = []
    for f in feats:
        if not f.get("geometry"):
            continue
        g = shapely.force_2d(shape(f["geometry"]))
        if not g.is_valid:
            g = g.buffer(0)
        p = f.get("properties") or {}
        # one spelling for joined names: "PASIR RIS - PUNGGOL" (2006 file) -> "PASIR RIS-PUNGGOL"
        df.append({"name": re.sub(r"\s*-\s*", "-", str(prop(p, key) or "").strip().upper()), "g": g, **{k: str(prop(p, k) or "").strip().upper() for k in extra}})
    df = pd.DataFrame(df)
    return [{"name": n, "g": shapely.union_all(list(grp["g"])), **{k: grp[k].iloc[0] for k in extra}}
            for n, grp in df.groupby("name", sort=True)]          # one shape per name


def locate(lon, lat, rows):
    """Index of the polygon that contains each point (point-in-polygon), else the nearest within 200 m, else -1."""
    pts = shapely.points(lon, lat)
    tree = shapely.STRtree([r["g"] for r in rows])
    hit = np.full(len(pts), -1)
    pi, gi = tree.query(pts, predicate="within")
    hit[pi] = gi
    miss = np.where(hit < 0)[0]
    if len(miss):
        near, dist = tree.query_nearest(pts[miss], return_distance=True, all_matches=False)
        ok = dist <= 200 / 111_000                                      # 200 m in degrees, near enough at 1.3 N
        hit[miss[near[0][ok]]] = near[1][ok]
    return hit, len(miss), int((hit < 0).sum())


def map_colours(rows, k=4):
    """Colour index per polygon so that no two neighbours share one (DSATUR, the usual map-colouring method; a
    planar map needs at most 4). Neighbours are polygons within about 10 m of each other."""
    gs = [r["g"] for r in rows]
    tree = shapely.STRtree(gs)
    nb = [set() for _ in gs]
    for i, g in enumerate(gs):
        for j in tree.query(g.buffer(0.0001), predicate="intersects"):
            if j != i:
                nb[i].add(int(j)); nb[int(j)].add(i)
    col = [-1] * len(gs)
    for _ in gs:
        i = max((x for x in range(len(gs)) if col[x] < 0), key=lambda x: (len({col[y] for y in nb[x] if col[y] >= 0}), len(nb[x])))
        used = {col[y] for y in nb[i]}
        col[i] = next(c for c in range(len(gs) + 1) if c not in used)
    return col


def simplify(rows, tol=0.0001, colours=False):
    cols = map_colours(rows) if colours else [None] * len(rows)
    feats = []
    for r, c in zip(rows, cols):
        g = shapely.set_precision(shapely.simplify(r["g"], tol, preserve_topology=True), 0.00001)
        if not g.is_empty:
            feats.append({"type": "Feature", "properties": {"n": r["name"].title(), **({"c": c} if c is not None else {})}, "geometry": mapping(g)})
    if colours:
        print(f"    {len(rows)} shapes shaded with {max(cols) + 1} colours, no two neighbours alike")
    return {"type": "FeatureCollection", "features": feats}


# ---------------------------------------------------------------- blocks
LOOKUP = OUT / "hdb_block_lookup_filled.csv"
if not LOOKUP.exists():
    LOOKUP = OUT / "hdb_block_lookup_from_V3F.csv"
print("Block lookup:", LOOKUP)
blk = pd.read_csv(LOOKUP, dtype={"postal_code": str}, low_memory=False)
blk["block"], blk["street_name"] = norm(blk["block"]), norm(blk["street_name"])
blk = blk.drop_duplicates(["block", "street_name"]).dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
print(f"  {len(blk):,} geocoded blocks")

# ---------------------------------------------------------------- sales
SALE_COLS = ["month", "town", "block", "street_name", "flat_type", "flat_model", "storey_range", "floor_area_sqm", "resale_price", "lease_commence_date"]
hdb = pd.read_csv(OUT / "hdb_resale_all.csv", low_memory=False, usecols=lambda c: c in SALE_COLS)
hdb["block"], hdb["street_name"] = norm(hdb["block"]), norm(hdb["street_name"])
hdb["ym"] = hdb["month"].astype(str).str[:7]
hdb["psf"] = hdb["resale_price"] / (hdb["floor_area_sqm"] * SQFT)
hdb["v"] = 0                                                           # 0 = before Jun 2006 (2001 boundaries)
for i, (_, start) in enumerate(GE, 1):
    hdb.loc[hdb["ym"] >= start, "v"] = i
last = hdb["ym"].max()
y, m = int(last[:4]), int(last[5:7])
first24 = f"{y - 2 + (m == 12):04d}-{(m % 12) + 1:02d}"                 # 24 months ending with the latest month
hdb = hdb.merge(blk[["block", "street_name"]].reset_index().rename(columns={"index": "bid"}), on=["block", "street_name"], how="left")
print(f"Sales: {len(hdb):,}, matched to a block {hdb['bid'].notna().mean():.1%}; {hdb['ym'].min()} to {last}; $ psf window {first24} to {last}")
hdb = hdb[hdb["bid"].notna()].copy()
hdb["bid"] = hdb["bid"].astype(int)

g = hdb.groupby("bid")
allc = pd.DataFrame({"n": g.size(), "first": g["ym"].min(), "last": g["ym"].max(), "town_s": g["town"].agg(lambda s: s.iloc[-1])})
nv = hdb.groupby(["bid", "v"]).size().unstack(fill_value=0).reindex(columns=range(len(GE) + 1), fill_value=0)
w = hdb[hdb["ym"] >= first24].groupby("bid")
win = pd.DataFrame({"n24": w.size(), "psf24": w["psf"].median(), "price24": w["resale_price"].median()})
recent = (hdb.sort_values("ym").groupby("bid").tail(5)
          .assign(r=lambda d: list(zip(d["ym"], d["flat_type"].str.title(), d["storey_range"].str.replace(" TO ", "-"),
                                       d["floor_area_sqm"].round(0).astype(int), d["resale_price"].round(0).astype(int))))
          .groupby("bid")["r"].apply(lambda s: [list(x) for x in reversed(list(s))]))

# ---------------------------------------------------------------- URA maps and the dated electoral boundaries
lon, lat = blk["longitude"].values, blk["latitude"].values
print("Reading the boundary maps ...")
pa = load(OUT / "MP2019_PlanningArea.geojson", "PLN_AREA_N", extra=("REGION_N",))
rg = load(OUT / "MP2019_Region.geojson", "REGION_N")
print(f"  {len(pa)} planning areas, {len(rg)} regions")
for label, rows, col in (("planning area", pa, "pa_c"), ("region", rg, "rg_c")):
    hit, outside, none = locate(lon, lat, rows)
    blk[col] = [rows[i]["name"] if i >= 0 else "" for i in hit]
    print(f"  {label}: {len(blk) - outside:,} blocks inside a polygon, {outside - none:,} by the nearest within 200 m, {none:,} not placed")
ED, EDN = {}, {}
for yr, start in GE:
    rows = load(OUT / f"ElectoralBoundary{yr}.geojson", "ED_DESC")
    hit, outside, none = locate(lon, lat, rows)
    EDN[yr] = [r["name"].title() for r in rows]
    blk[f"ed{yr}"] = hit                                              # index into EDN[yr], -1 = not placed
    ED[yr] = simplify(rows, colours=True)
    print(f"  GE{yr} (from {start}): {len(rows)} divisions; {len(blk) - outside:,} blocks inside, {outside - none:,} nearest, {none:,} not placed")

pc = blk["postal_code"].astype(str).str.extract(r"(\d{6})")[0]
blk["d_c"] = pc.str[:2].map(SECTOR_TO_D)
ccr = blk["d_c"].isin([9, 10, 11]) | blk["pa_c"].isin(["DOWNTOWN CORE", "SOUTHERN ISLANDS"])
blk["seg_c"] = np.where(blk["rg_c"].eq(""), "", np.where(~blk["rg_c"].eq("CENTRAL REGION"), "OCR", np.where(ccr, "CCR", "RCR")))

# ---------------------------------------------------------------- your V3F master: district, segment, URA areas
for c in ("d", "seg", "pa", "rg", "sz"):
    blk[c] = np.nan
mf = sorted(glob.glob(str(OUT / "hdb_master_geocoded*V3F*.csv")))
if mf:
    print(f"V3F master: {mf[0]}")
    cols = ["block", "street_name", "district", "region", "ura_planning_area", "ura_region", "ura_subzone",
            "month", "electoral_boundary_version", "electoral_division"]
    ms = pd.read_csv(mf[0], usecols=lambda c: c in cols, low_memory=False)
    ms["block"], ms["street_name"] = norm(ms["block"]), norm(ms["street_name"])
    mode = lambda s: s.dropna().mode().iloc[0] if s.notna().any() else np.nan
    mb = ms.groupby(["block", "street_name"]).agg(d=("district", mode), seg=("region", mode), pa=("ura_planning_area", mode),
                                                  rg=("ura_region", mode), sz=("ura_subzone", mode)).reset_index()
    blk = blk.drop(columns=["d", "seg", "pa", "rg", "sz"]).reset_index().merge(mb, on=["block", "street_name"], how="left").set_index("index")   # keep the block ids
    have = blk["seg"].notna()
    print(f"  {have.sum():,} of {len(blk):,} blocks found in the master; the rest are placed from the maps")
    same_txt = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\.0$", "", regex=True)
    for a, b, label in (("d", "d_c", "postal district"), ("seg", "seg_c", "market segment"), ("pa", "pa_c", "planning area"), ("rg", "rg_c", "region")):
        x, yv = same_txt(blk.loc[have, a]), same_txt(blk.loc[have, b])
        print(f"  check, {label}: master and maps agree for {(x == yv).mean():.1%} of the master's blocks")
        if (x != yv).any():
            diff = pd.DataFrame({"master": x[x != yv], "maps": yv[x != yv]}).value_counts().head(8)
            print("    most common differences (master -> maps):", ", ".join(f"{m} -> {n}: {c:,}" for (m, n), c in diff.items()))
    # cross-check the electoral divisions: the master switches at the start of a year, this script at polling day,
    # so compare only the years well inside each version
    if {"electoral_boundary_version", "electoral_division", "month"} <= set(ms.columns):
        ms["ver"] = ms["electoral_boundary_version"].astype(str).str.extract(r"(\d{4})")[0].astype(float)
        key = ms.dropna(subset=["ver", "electoral_division"]).groupby(["block", "street_name", "ver"])["electoral_division"].agg(mode).reset_index()
        key = key.merge(blk[["block", "street_name"] + [f"ed{yr}" for yr, _ in GE]], on=["block", "street_name"])
        for yr, _ in GE:
            k = key[key["ver"] == yr]
            if len(k):
                ours = [EDN[yr][i].upper() if i >= 0 else "" for i in k[f"ed{yr}"]]
                same = (k["electoral_division"].astype(str).str.upper().str.strip().str.replace(r"\s*-\s*", "-", regex=True).values == np.array(ours))
                print(f"  check, GE{yr} constituency: master and point-in-polygon agree for {same.mean():.1%} of {len(k):,} blocks")
                if (~same).any():
                    diff = pd.DataFrame({"master": k["electoral_division"].astype(str).str.upper().values[~same], "pip": np.array(ours)[~same]}).value_counts().head(8)
                    print("    most common differences (master -> point-in-polygon):", ", ".join(f"{m} -> {n}: {c:,}" for (m, n), c in diff.items()))
else:
    print("V3F master not found in hdb_data/ (hdb_master_geocoded*V3F*.csv): every block is placed from the maps")
for a, b in (("d", "d_c"), ("pa", "pa_c"), ("rg", "rg_c")):
    blk[a] = blk[a].where(blk[a].notna() & (blk[a].astype(str) != ""), blk[b])
# market segment by URA's own definition (the one URA uses for private homes), from the district, planning area and region
# above, so HDB and private property can share it; the master's own segment column (by district alone) is not used
dnum = pd.to_numeric(blk["d"], errors="coerce")
pa_u, rg_u = blk["pa"].astype(str).str.upper(), blk["rg"].astype(str).str.upper()
ccr = dnum.isin([9, 10, 11]) | pa_u.isin(["DOWNTOWN CORE", "SOUTHERN ISLANDS"])
blk["seg"] = np.where(rg_u.isin(["", "NAN"]), "", np.where(~rg_u.eq("CENTRAL REGION"), "OCR", np.where(ccr, "CCR", "RCR")))
print("  market segment:", blk["seg"].value_counts().to_dict())

# ---------------------------------------------------------------- write
blk = blk.join(allc).join(win).join(nv.rename(columns=lambda c: f"nv{c}")).join(recent.rename("recent"))
blk = blk[blk["n"].notna()].copy()                                     # blocks with at least one sale
breaks = [int(round(x, -1)) for x in np.quantile(blk["psf24"].dropna(), [i / 7 for i in range(1, 7)])]
num = lambda v: (int(float(v)) if pd.notna(v) and str(v).strip() not in ("", "nan") else None)
txt = lambda v: (str(v).title() if pd.notna(v) and str(v).strip() not in ("", "nan") else "")
COLS = ["b", "s", "town", "la", "lo", "pc", "pa", "rg", "sz", "d", "seg", "ed", "nv", "n", "first", "last", "n24", "psf24", "price24", "recent"]
rows = []
for r in blk.itertuples():
    rows.append([r.block, r.street_name, str(r.town_s).title(), round(r.latitude, 5), round(r.longitude, 5),
                 (pc[r.Index] if isinstance(pc[r.Index], str) else ""), txt(r.pa), txt(r.rg), txt(r.sz), num(r.d),
                 str(r.seg).upper() if txt(r.seg) else "", [int(getattr(r, f"ed{yr}")) for yr, _ in GE],
                 [int(getattr(r, f"nv{i}")) for i in range(len(GE) + 1)], int(r.n), r.first, r.last,
                 (int(r.n24) if pd.notna(r.n24) else 0), (int(round(r.psf24)) if pd.notna(r.psf24) else None),
                 (int(round(r.price24, -3)) if pd.notna(r.price24) else None), r.recent if isinstance(r.recent, list) else []])
data = {"built": pd.Timestamp.now().strftime("%Y-%m-%d"), "latest": last, "from24": first24, "breaks": breaks,
        "sales": int(len(hdb)), "ge": [[yr, start] for yr, start in GE], "ed_names": {str(k): v for k, v in EDN.items()},
        "cols": COLS, "blocks": rows,
        "layers": {"pa": simplify(pa, colours=True), "rg": simplify(rg, 0.0002), **{f"ed{yr}": ED[yr] for yr, _ in GE}}}
# ---------------------------------------------------------------- every transaction, one file per month
row_of = {bid: i for i, bid in enumerate(blk.index)}                 # block id -> position in "blocks"
FT = sorted(hdb["flat_type"].astype(str).str.title().unique())
FM = sorted(hdb["flat_model"].astype(str).str.title().unique()) if "flat_model" in hdb else []
SD = Path("hdb_sales")
SD.mkdir(exist_ok=True)
for f in SD.glob("*.json"):
    f.unlink()
hs = hdb[hdb["bid"].isin(row_of)].copy()
hs["bi"] = hs["bid"].map(row_of)
hs["fti"] = hs["flat_type"].astype(str).str.title().map({t: i for i, t in enumerate(FT)})
hs["fmi"] = hs["flat_model"].astype(str).str.title().map({t: i for i, t in enumerate(FM)}) if FM else -1
hs["lc"] = pd.to_numeric(hs["lease_commence_date"], errors="coerce").fillna(0).astype(int) if "lease_commence_date" in hs else 0
hs["sr"] = hs["storey_range"].astype(str).str.replace(" TO ", "-")
months = []
for ym, grp in hs.sort_values(["ym", "resale_price"], ascending=[True, False]).groupby("ym"):
    recs = list(zip(grp["bi"].astype(int), grp["fti"].astype(int), np.asarray(grp["fmi"]).astype(int).tolist() if FM else [-1] * len(grp),
                    grp["sr"], grp["floor_area_sqm"].round(1).astype(float), grp["resale_price"].round(0).astype(int), grp["lc"].astype(int)))
    (SD / f"{ym}.json").write_text(json.dumps({"m": ym, "r": [list(map(lambda v: v.item() if hasattr(v, "item") else v, r)) for r in recs]},
                                              separators=(",", ":")), encoding="utf-8")
    months.append([ym, len(grp)])
print(f"Saved hdb_sales/: {len(months)} months, {sum(n for _, n in months):,} transactions, "
      f"{sum(f.stat().st_size for f in SD.glob('*.json')) / 1e6:.1f} MB")
data.update({"months": months, "flat_types": FT, "flat_models": FM})
out = "window.HDB_MAP = " + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n"
Path("hdb_map.js").write_text(out, encoding="utf-8")
print(f"\nSaved hdb_map.js: {len(rows):,} blocks with {len(hdb):,} sales, {len(out) / 1e6:.1f} MB; "
      f"$ psf colour breaks (24 months to {last}): {breaks}")
pre = int(hdb["v"].eq(0).sum())
print(f"Sales before Jun 2006 (2001 boundaries, not published): {pre:,} ({pre / len(hdb):.1%})")
