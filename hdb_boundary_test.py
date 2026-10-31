"""Does MOE's land-boundary rule (from October 2021) price better than the school point?  A fair test (page unchanged)

hdb_school_test.py could not judge it: the boundary rule starts in October 2021, but those models train only up to 2019,
so the boundary flag never appeared in training. Here the training years include the rule:
  validation   train on sales up to 2022 (15 months of the rule: Oct 2021 - Dec 2022), predict 2023
  check        train on sales up to 2023, predict 2024-2026 once
Candidates (both use the model's dated popular schools; only the two school columns differ):
  S    the page model: distance from the school's POINT, 1 km flag
  SR   from October 2021 (the month after MOE announced the measure on 9 Sep 2021): distance from the school's LAND
       BOUNDARY to the block's outline (block_school_boundary.csv); before that, the point as in S
Rule, set before the run: SR replaces S only if it beats S by PREFER_MARGIN ($0.5k) on the 2023 validation.
Note: 2024-2026 were already part of the 2020-2026 benchmark scored for S, so the check is labelled as such, not as an
untouched test. Every school was at its home site by October 2021 except Angsana (June 2022): blocks whose nearest school
by boundary is Angsana keep the point values until then.

Needs hdb_data/block_school_boundary.csv (from hdb_school_boundary.py).
Runs hdb_location_model.py unchanged first (about 6-8 minutes), then about 2 more. Prints only; nothing is written.
    conda activate dsai-m3
    python hdb_boundary_test.py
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
g = runpy.run_path("hdb_location_model.py", run_name="boundary_test")
hdb, design, ALL, MARGIN = g["hdb"], g["design"], g["ALL"], g["PREFER_MARGIN"]
skey = next(n for n in ALL if n.startswith("S"))
scols, sflat, _ = ALL[skey]
for c in (SCH, FLAG):
    assert c in scols, f"model S has no {c} column"

nz = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\s+", " ", regex=True)
bd = pd.read_csv(OUT / "block_school_boundary.csv", usecols=["block", "street_name", "nearest_school_by_boundary", "boundary_m"])
bd["block"], bd["street_name"] = nz(bd["block"]), nz(bd["street_name"])
bd = bd.drop_duplicates(["block", "street_name"])
m = pd.DataFrame({"block": nz(hdb["block"]), "street_name": nz(hdb["street_name"])}).merge(bd, on=["block", "street_name"], how="left")
bkm = m["boundary_m"].values / 1000.0
after = hdb["date"].values >= np.datetime64(RULE_FROM)
angsana_early = m["nearest_school_by_boundary"].astype(str).str.upper().str.contains("ANGSANA").values & \
    (hdb["date"].values < np.datetime64("2022-06-01"))
use = after & ~np.isnan(bkm) & ~angsana_early
hdb["r_km"] = np.where(use, bkm, hdb[SCH].values)
hdb["r_1"] = (hdb["r_km"] <= 1.0).astype(float)
yr = hdb["year"].values
print(f"\nBoundary rule from {RULE_FROM:%b %Y}: boundary distance used for {use[after].mean():.1%} of the sales since then "
      f"(the rest keep the point); 1 km flag {hdb.loc[after, FLAG].mean():.1%} by point vs {hdb.loc[after, 'r_1'].mean():.1%} by boundary")
for Y in (VAL_YEAR, CHECK_FROM):
    print(f"  training sales up to {Y - 1} under the rule: {int((after & (yr < Y)).sum()):,} "
          f"(flag switched on by the boundary: {int((after & (yr < Y) & (hdb['r_1'].values == 1) & (hdb[FLAG].values == 0)).sum()):,})")

base = [c for c in scols if c not in (SCH, FLAG)]
CANDS = {"S   point (page model)": scols, "SR  boundary from Oct 2021": base + ["r_km", "r_1"]}
y = hdb["price_k"].values
rows = []
for name, cc in CANDS.items():
    X = design(cc, sflat, hdb)
    tr, va = yr < VAL_YEAR, yr == VAL_YEAR
    mv = LinearRegression().fit(X[tr], y[tr])
    ev = mv.predict(X[va]) - y[va]
    tr2, te = yr < CHECK_FROM, yr >= CHECK_FROM
    mt = LinearRegression().fit(X[tr2], y[tr2])
    et = mt.predict(X[te]) - y[te]
    ct = pd.Series(mt.coef_, index=X.columns)
    fl = "r_1" if "r_1" in cc else FLAG
    km = "r_km" if "r_km" in cc else SCH
    # error of the sales whose flag differs between the two rules (where the choice can matter)
    diff = (hdb["r_1"].values != hdb[FLAG].values)
    rows.append({"model": name, f"val_{VAL_YEAR}_mae_k": round(float(np.abs(ev).mean()), 2),
                 f"check_{CHECK_FROM}_on_mae_k": round(float(np.abs(et).mean()), 2), "check_bias_k": round(float(et.mean()), 1),
                 "check_mae_where_rules_differ_k": round(float(np.abs(et[diff[te]]).mean()), 1),
                 "flag_coef_k (trained to 2023)": round(float(ct[fl]), 2), "km_coef_k": round(float(ct[km]), 2)})
    del X
res = pd.DataFrame(rows)
print(f"\nValidation {VAL_YEAR} (trained to {VAL_YEAR - 1}) and check {CHECK_FROM}-{int(yr.max())} (trained to {CHECK_FROM - 1}), $k:")
print(res.to_string(index=False))
vs, vr = res.iloc[0, 1], res.iloc[1, 1]
chosen = "SR" if vs - vr >= MARGIN else "S"
print(f"\nValidation {VAL_YEAR}: S {vs:.2f}k, SR {vr:.2f}k (SR must beat S by {MARGIN}k). Chosen: {chosen}")
print(f"Sales whose 1 km flag differs between the rules in {CHECK_FROM}-{int(yr.max())}: "
      f"{int(((hdb['r_1'].values != hdb[FLAG].values) & (yr >= CHECK_FROM)).sum()):,}")
print("\nReading: the boundary rule changes the flag for only a few % of sales, so the overall MAE can barely move; the "
      "column 'where rules differ' shows the error on exactly those sales, where a better rule should show up first.")
