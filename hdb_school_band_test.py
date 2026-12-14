"""Popular primary schools: which way of using the distance prices best?  (an experiment; page unchanged)

MOE's land-boundary rule is used for every sale from October 2021 in every candidate below except S (it is the actual
rule, whatever it does to the error): the distance from the school's LAND BOUNDARY to the block's outline, both found by
point-in-polygon in hdb_school_boundary.py. Before October 2021 the school's point is used, as MOE did then.

Candidates (everything else is the page model, model S of hdb_location_model.py):
  S     page model: distance from the school's POINT + 1 km flag                        (reference only)
  SR    boundary from Oct 2021: distance + 1 km flag
  C2    SR + 1-2 km band flag, distance capped at 2 km                                  (the 20 Nov design)
  BL    bands + log distance: 1 km flag + 1-2 km flag + log(1 + km), no cap
  BLN   BL + number of popular schools within 2 km of the block (at the sale date)
Why BL: the 2 km cap sets most blocks to exactly 2 km, so the distance says nothing about them. The two flags carry MOE's
ballot priority (within 1 km, 1-2 km); log(1 + km) keeps 2 km and 6 km apart while each further km matters less.

Rule, set before the run: among SR, C2, BL and BLN, the simplest one wins unless a richer one beats it by PREFER_MARGIN
on the 2023 validation (order of simplicity: SR, BL, C2, BLN). S is shown only for comparison.
    validation   train on sales up to 2022, predict 2023
    check        train on sales up to 2023, predict 2024-2026 (part of the earlier 2020-2026 benchmark, labelled as such)

Needs hdb_data/block_school_boundary.csv (from hdb_school_boundary.py). Distances there are kept for schools within
2.5 km; a block with no school that close keeps its point distance.
Runs hdb_location_model.py unchanged first (about 6-8 minutes), then about 3 more. Prints only; nothing is written.
    conda activate dsai-m3
    python hdb_school_band_test.py
"""
import runpy
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

OUT = Path("hdb_data")
SCH, FLAG = "dist_to_nearest_high_demand_primary_school_km", "within_1km_high_demand_primary_school_flag"
RULE_FROM = pd.Timestamp("2021-10-01")
VAL_YEAR, CHECK_FROM = 2023, 2024

print("Running hdb_location_model.py (unchanged) to build the sales and features ...")
g = runpy.run_path("hdb_location_model.py", run_name="band_test")
hdb, design, ALL, MARGIN = g["hdb"], g["design"], g["ALL"], g["PREFER_MARGIN"]
skey = next(n for n in ALL if n.startswith("S"))
scols, sflat, _ = ALL[skey]
for c in (SCH, FLAG):
    assert c in scols, f"model S has no {c} column"

# ---------------------------------------------------------------- the boundary distance from October 2021
nz = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\s+", " ", regex=True)
bd = pd.read_csv(OUT / "block_school_boundary.csv", usecols=["block", "street_name", "nearest_school_by_boundary", "boundary_m"])
bd["block"], bd["street_name"] = nz(bd["block"]), nz(bd["street_name"])
bd = bd.drop_duplicates(["block", "street_name"])
m = pd.DataFrame({"block": nz(hdb["block"]), "street_name": nz(hdb["street_name"])}).merge(bd, on=["block", "street_name"], how="left")
bkm = m["boundary_m"].values / 1000.0
after = hdb["date"].values >= np.datetime64(RULE_FROM)
angsana_early = m["nearest_school_by_boundary"].astype(str).str.upper().str.contains("ANGSANA").values & \
    (hdb["date"].values < np.datetime64("2022-06-01"))            # Angsana moved to its home site in June 2022
use = after & ~np.isnan(bkm) & ~angsana_early
km = np.where(use, bkm, hdb[SCH].values)
hdb["r_km"] = km
hdb["r_1"] = (km <= 1.0).astype(float)
hdb["r_12"] = ((km > 1.0) & (km <= 2.0)).astype(float)
hdb["r_km_cap2"] = np.minimum(km, 2.0)
hdb["r_logkm"] = np.log1p(km)

# ---------------------------------------------------------------- popular schools within 2 km at the sale date (by point)
dS, s_open, pos = g["_dS"], g["_s_open"], g["_pos"]
brow = pos[hdb["bid"].values].values
n2 = np.zeros(len(hdb))
dates = hdb["date"].values
for d in np.unique(dates):
    rows = np.where(dates == d)[0]
    ok = (s_open.isna() | (s_open <= pd.Timestamp(d))).values
    n2[rows] = ((dS[brow[rows]] <= 2.0) & ok).sum(axis=1)
hdb["r_n2"] = n2

yr = hdb["year"].values
a = after
print(f"\nBoundary rule from {RULE_FROM:%b %Y}: boundary distance used for {use[a].mean():.1%} of the sales since then")
print(f"Sales since Oct 2021: within 1 km {hdb.loc[a, 'r_1'].mean():.1%}, 1-2 km {hdb.loc[a, 'r_12'].mean():.1%}, "
      f"beyond 2 km {1 - hdb.loc[a, 'r_1'].mean() - hdb.loc[a, 'r_12'].mean():.1%}")
print(f"Share of ALL sales sitting exactly at the 2 km cap in C2: {(hdb['r_km_cap2'] >= 2.0).mean():.1%} "
      f"(for these the capped distance carries no information)")
print(f"Popular schools within 2 km: median {np.median(n2):.0f}, 90th percentile {np.percentile(n2, 90):.0f}, max {n2.max():.0f}")

# ---------------------------------------------------------------- fit and score
base = [c for c in scols if c not in (SCH, FLAG)]
CANDS = {
    "S    point (page model)":            scols,
    "SR   boundary, km + 1 km flag":       base + ["r_km", "r_1"],
    "BL   bands + log(1+km), no cap":      base + ["r_1", "r_12", "r_logkm"],
    "C2   bands + km capped at 2":         base + ["r_1", "r_12", "r_km_cap2"],
    "BLN  BL + schools within 2 km":       base + ["r_1", "r_12", "r_logkm", "r_n2"],
}
SHOW = ["r_1", "r_12", "r_km", "r_logkm", "r_km_cap2", "r_n2", FLAG, SCH]
y = hdb["price_k"].values
rows, coefs = [], {}
for name, cc in CANDS.items():
    X = design(cc, sflat, hdb)
    tr, va = yr < VAL_YEAR, yr == VAL_YEAR
    ev = LinearRegression().fit(X[tr], y[tr]).predict(X[va]) - y[va]
    tr2, te = yr < CHECK_FROM, yr >= CHECK_FROM
    mt = LinearRegression().fit(X[tr2], y[tr2])
    et = mt.predict(X[te]) - y[te]
    ct = pd.Series(mt.coef_, index=X.columns)
    coefs[name.split()[0]] = {c: round(float(ct[c]), 2) for c in SHOW if c in ct}
    near = (hdb["r_km"].values <= 2.0)[te]                         # where the school columns should matter most
    rows.append({"model": name, f"val_{VAL_YEAR}_mae_k": round(float(np.abs(ev).mean()), 2),
                 f"check_{CHECK_FROM}_on_mae_k": round(float(np.abs(et).mean()), 2), "check_bias_k": round(float(et.mean()), 1),
                 "check_mae_within_2km_k": round(float(np.abs(et[near]).mean()), 2),
                 "check_mae_beyond_2km_k": round(float(np.abs(et[~near]).mean()), 2)})
    del X
res = pd.DataFrame(rows)
print(f"\nValidation {VAL_YEAR} (trained to {VAL_YEAR - 1}) and check {CHECK_FROM}-{int(yr.max())} (trained to {CHECK_FROM - 1}), $k:")
print(res.to_string(index=False))
print("\nSchool coefficients, trained to 2023 ($k; r_logkm is $k per unit of log(1 + km)):")
for k, v in coefs.items():
    print(f"  {k:4s} " + ", ".join(f"{c} {x:+.2f}" for c, x in v.items()))

# ---------------------------------------------------------------- the rule set before the run
val = dict(zip([n.split()[0] for n in CANDS], res[f"val_{VAL_YEAR}_mae_k"]))
chosen = "SR"
for richer in ("BL", "C2", "BLN"):
    if val[chosen] - val[richer] >= MARGIN:
        chosen = richer
print(f"\nValidation {VAL_YEAR}: " + ", ".join(f"{k} {v:.2f}k" for k, v in val.items()))
print(f"Rule: simplest of SR, BL, C2, BLN unless a richer one beats it by {MARGIN}k. Chosen: {chosen}")
print("Reading: the school columns change the price of only some sales, so the overall MAE moves little; the columns "
      "'within 2 km' and 'beyond 2 km' show where each design gains or loses.")
