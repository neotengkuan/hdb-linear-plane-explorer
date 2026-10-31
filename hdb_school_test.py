"""Which popular primary schools carry a premium, and is a 1-2 km band worth adding?  (an experiment; page unchanged)

Model S (now dated) counts all 75 high-demand schools (the Phase 2B list and the Phase 2C list) with the distance to the
nearest one and a 0/1 flag for one within 1 km. About 71% of blocks are within 1 km of one of them, so the flag mostly
separates the other 29% rather than marking a premium location. Candidates, every school DATED at its home site
(school_home_sites.csv, holding sites ignored), each replacing S's two school columns:
  S      all 75 schools: distance + 1 km flag (the page model)
  B      Phase 2B list only (the most oversubscribed): distance + 1 km flag
  BC     two flags, one for a 2B school within 1 km and one for a 2C-only school within 1 km, + distance to the nearest
         of all: the regression weighs the two lists itself
  SB     all 75 with bands: distance + within 1 km + 1-2 km (MOE's ballot priority bands)
  BB     2B only with bands
  SR     S, but from the month after MOE announced the boundary rule (9 Sep 2021, applied from the 2022 P1 exercise):
         distance and 1 km flag measured from the school's LAND BOUNDARY to the block's outline (block_school_boundary.csv,
         from hdb_school_boundary.py); before that, the school's point as now
  SBR    SR with bands (1 km and 1-2 km), both by the boundary from October 2021
Same rule as every other candidate, set before the run: 2015-2019 time-series validation chooses; a candidate replaces
S only if it beats S by PREFER_MARGIN ($0.5k). Then the 2020-2026 benchmark is scored once for all (for the record).
Also printed: the share of sales and of blocks each flag covers, and the premium each version measures.

Not tested here: an MRT-style announcement stage for new or moved schools. It needs the date each opening or move was
ANNOUNCED, and only a few are known (e.g. Westwood, Riverside, Sengkang Green announced June 2012); a guessed lead time
would be invented data.

Needs hdb_data/mall_school_locations.csv, school_home_sites.csv (with its "list" column: 2B or 2C) and, for SR and SBR,
block_school_boundary.csv (if it is missing, SR and SBR are skipped). The boundary file gives each block's nearest
school by boundary among today's schools; every school was at its home site by October 2021 except Angsana (new site
June 2022), so blocks whose nearest-by-boundary school is Angsana keep the point values until June 2022.
Runs hdb_location_model.py unchanged first (about 6-8 minutes), then a few more. Prints only; nothing is written.
    conda activate dsai-m3
    python hdb_school_test.py
"""
import runpy
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

OUT = Path("hdb_data")
SCH, FLAG = "dist_to_nearest_high_demand_primary_school_km", "within_1km_high_demand_primary_school_flag"

print("Running hdb_location_model.py (unchanged) to build the sales and features ...")
g = runpy.run_path("hdb_location_model.py", run_name="school_test")
hdb, design, ALL = g["hdb"], g["design"], g["ALL"]
VAL_YEARS, TEST_FROM, MARGIN = g["VAL_YEARS"], g["TEST_FROM"], g["PREFER_MARGIN"]
skey = next(n for n in ALL if n.startswith("S"))
scols, sflat, _ = ALL[skey]
for c in (SCH, FLAG):
    assert c in scols, f"model S has no {c} column"

# ---------------------------------------------------------------- schools: position, list, home-site month
loc = pd.read_csv(OUT / "mall_school_locations.csv").dropna(subset=["lat", "lon"])
sd = pd.read_csv(OUT / "school_home_sites.csv")
key = lambda s: s.astype(str).str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
Sc = loc[loc["kind"] == "school"].assign(k=lambda d: key(d["name"]))
Sc = Sc.merge(sd.assign(k=key(sd["name"]))[["k", "list", "home_site_from_ym"]], on="k", how="left")
Sc["list"] = Sc["list"].astype(str).str.upper().str.strip()


def month(v):
    if pd.isna(v) or str(v).strip() == "":
        return pd.NaT
    s = str(v).strip()
    return pd.Timestamp((s[:7] if len(s) >= 7 and s[4] == "-" else s[:4] + "-01") + "-01")


Sc["open_m"] = Sc["home_site_from_ym"].map(month)
is2b = Sc["list"].eq("2B").values
print(f"\n{len(Sc)} schools with a position: {is2b.sum()} on the 2B list, {(~is2b).sum()} on the 2C list only"
      + (f"; no list for {Sc['list'].isin(['NAN', '']).sum()}" if Sc["list"].isin(["NAN", ""]).any() else ""))
print("2B list:", ", ".join(sorted(Sc.loc[is2b, "name"])))


def km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


blk = hdb[["bid", "latitude", "longitude"]].drop_duplicates("bid").set_index("bid").sort_index()
pos = pd.Series(np.arange(len(blk)), index=blk.index)
dS = km(blk["latitude"].values[:, None], blk["longitude"].values[:, None], Sc["lat"].values[None, :], Sc["lon"].values[None, :])
b = pos[hdb["bid"].values].values
d_all, d_2b, d_2c = (np.full(len(hdb), np.inf) for _ in range(3))
dates = hdb["date"].values
for d in np.unique(dates):
    rows = np.where(dates == d)[0]
    ok = (Sc["open_m"].isna() | (Sc["open_m"] <= pd.Timestamp(d))).values
    dd = dS[b[rows]]
    d_all[rows] = np.where(ok, dd, np.inf).min(axis=1)
    d_2b[rows] = np.where(ok & is2b, dd, np.inf).min(axis=1)
    d_2c[rows] = np.where(ok & ~is2b, dd, np.inf).min(axis=1)
hdb["s_all_km"] = d_all
hdb["s_2b_km"] = np.minimum(d_2b, 15.0)                               # cap: no 2B school open is rare, avoid inf
hdb["f_all_1"] = (d_all <= 1.0).astype(float)
hdb["f_all_12"] = ((d_all > 1.0) & (d_all <= 2.0)).astype(float)
hdb["f_2b_1"] = (d_2b <= 1.0).astype(float)
hdb["f_2b_12"] = ((d_2b > 1.0) & (d_2b <= 2.0)).astype(float)
hdb["f_2conly_1"] = ((d_2c <= 1.0) & (d_2b > 1.0)).astype(float)
chk = (hdb["f_all_1"].values == hdb[FLAG].fillna(0).values).mean()
print(f"\nCheck: the rebuilt 'all 75, 1 km' flag equals the model's dated flag for {chk:.1%} of sales")

# ---------------------------------------------------------------- the boundary rule from the month after it was announced
RULE_FROM = pd.Timestamp("2021-10-01")             # MOE announced the land-boundary measure on 9 Sep 2021 (2022 P1 exercise)
BND = OUT / "block_school_boundary.csv"
HAS_BND = BND.exists()
if HAS_BND:
    nz = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\s+", " ", regex=True)
    bd = pd.read_csv(BND, usecols=["block", "street_name", "nearest_school_by_boundary", "boundary_m"])
    bd["block"], bd["street_name"] = nz(bd["block"]), nz(bd["street_name"])
    bd = bd.drop_duplicates(["block", "street_name"])
    m = pd.DataFrame({"block": nz(hdb["block"]), "street_name": nz(hdb["street_name"])}).merge(bd, on=["block", "street_name"], how="left")
    bkm = m["boundary_m"].values / 1000.0
    found = ~np.isnan(bkm)
    after = (hdb["date"].values >= np.datetime64(RULE_FROM))
    angsana_early = m["nearest_school_by_boundary"].astype(str).str.upper().str.contains("ANGSANA").values & \
        (hdb["date"].values < np.datetime64("2022-06-01"))
    use = after & found & ~angsana_early
    hdb["r_km"] = np.where(use, bkm, d_all)
    hdb["r_1"] = (hdb["r_km"] <= 1.0).astype(float)
    hdb["r_12"] = ((hdb["r_km"] > 1.0) & (hdb["r_km"] <= 2.0)).astype(float)
    print(f"\nBoundary rule from {RULE_FROM:%b %Y}: boundary distance found for {found[after].mean():.1%} of sales from then; "
          f"1 km flag {hdb.loc[after, 'f_all_1'].mean():.1%} by point vs {hdb.loc[after, 'r_1'].mean():.1%} by boundary "
          f"(gains {((hdb['r_1'] == 1) & (hdb['f_all_1'] == 0))[after].mean():.1%} of those sales, loses {((hdb['r_1'] == 0) & (hdb['f_all_1'] == 1))[after].mean():.1%})")
else:
    print(f"\n{BND} not found: SR and SBR skipped")

# ---------------------------------------------------------------- how much each flag covers
yr = hdb["year"].values
cov = pd.DataFrame({
    "flag": ["all 75 within 1 km", "all 75 within 1-2 km", "2B within 1 km", "2B within 1-2 km", "2C-only within 1 km (no 2B within 1 km)"],
    "col": ["f_all_1", "f_all_12", "f_2b_1", "f_2b_12", "f_2conly_1"]})
blk_today = hdb[hdb["year"] == yr.max()].drop_duplicates("bid")
if HAS_BND:
    cov = pd.concat([cov, pd.DataFrame({"flag": ["boundary rule from Oct 2021: within 1 km", "boundary rule from Oct 2021: 1-2 km"],
                                        "col": ["r_1", "r_12"]})], ignore_index=True)
cov["sales_all_years_%"] = [round(hdb[c].mean() * 100, 1) for c in cov["col"]]
cov["sales_2020_on_%"] = [round(hdb.loc[yr >= TEST_FROM, c].mean() * 100, 1) for c in cov["col"]]
cov[f"blocks_sold_in_{int(yr.max())}_%"] = [round(blk_today[c].mean() * 100, 1) for c in cov["col"]]
print("\nHow much each flag covers (dated: only schools at their home site by the sale month):")
print(cov.drop(columns="col").to_string(index=False))

# ---------------------------------------------------------------- the candidates
base = [c for c in scols if c not in (SCH, FLAG)]
CANDS = {"S   all 75: distance + 1 km flag (page)": scols,
         "B   2B only: distance + 1 km flag": base + ["s_2b_km", "f_2b_1"],
         "BC  2B flag + 2C-only flag + distance (all)": base + ["s_all_km", "f_2b_1", "f_2conly_1"],
         "SB  all 75 with bands: distance + 1 km + 1-2 km": base + ["s_all_km", "f_all_1", "f_all_12"],
         "BB  2B only with bands: distance + 1 km + 1-2 km": base + ["s_2b_km", "f_2b_1", "f_2b_12"]}
if HAS_BND:
    CANDS["SR  S, boundary rule from Oct 2021"] = base + ["r_km", "r_1"]
    CANDS["SBR SR with bands (1 km + 1-2 km)"] = base + ["r_km", "r_1", "r_12"]
y = hdb["price_k"].values
pred, cv = {}, {}
for name, cc in CANDS.items():
    X = design(cc, sflat, hdb)
    pred[name] = {}
    for Y in VAL_YEARS + [TEST_FROM]:
        tr, pr = yr < Y, (yr == Y) if Y != TEST_FROM else (yr >= TEST_FROM)
        pred[name][Y] = (LinearRegression().fit(X[tr], y[tr]).predict(X[pr]), pr)
    cv[name] = [float(np.abs(pred[name][Y][0] - y[pred[name][Y][1]]).mean()) for Y in VAL_YEARS]
    del X
tab = pd.DataFrame(cv, index=VAL_YEARS).T.round(1)
tab["mean"] = tab.mean(axis=1).round(1)
print(f"\nValidation MAE ($k), each year predicted from the years before it ({TEST_FROM} on not used):")
print(tab.to_string())
means = tab["mean"]
sname = next(iter(CANDS))
best = means.idxmin()
chosen = best if best != sname and means[sname] - means[best] >= MARGIN else sname
print(f"\nBest validation mean: {best.split()[0]} ${means[best]:.1f}k; S ${means[sname]:.1f}k "
      f"(a candidate must beat S by ${MARGIN}k). Chosen: {chosen.split()[0]}")

rows = []
for name in CANDS:
    p, m = pred[name][TEST_FROM]
    e = p - y[m]
    rows.append({"model": name, "cv_mean_k": means[name], "test_mae_k": round(float(np.abs(e).mean()), 1),
                 "test_rmse_k": round(float(np.sqrt((e ** 2).mean())), 1), "test_bias_k": round(float(e.mean()), 1)})
print(f"\nOut-of-time benchmark {TEST_FROM}-{int(yr.max())}, scored once (the choice above was made before this):")
print(pd.DataFrame(rows).to_string(index=False))

# ---------------------------------------------------------------- what each measures (all sales)
LBL = {SCH: "km to nearest (all)", FLAG: "within 1 km (all)", "s_all_km": "km to nearest (all)", "s_2b_km": "km to nearest 2B",
       "f_all_1": "within 1 km (all)", "f_all_12": "1-2 km (all)", "f_2b_1": "2B within 1 km", "f_2b_12": "2B 1-2 km",
       "f_2conly_1": "2C-only within 1 km", "r_km": "km (point; boundary from Oct 2021)",
       "r_1": "within 1 km (boundary from Oct 2021)", "r_12": "1-2 km (boundary from Oct 2021)"}
print("\nSchool coefficients, trained on all sales ($k per km; $k for a flag, compared with a flat beyond it):")
for name, cc in CANDS.items():
    Xa = design(cc, sflat, hdb)
    c = pd.Series(LinearRegression().fit(Xa, y).coef_, index=Xa.columns)
    print(f"  {name:<52} " + "   ".join(f"{LBL[k]} {c[k]:+.2f}" for k in cc if k in LBL))
    del Xa
print("\nReading: if the 2B flag is clearly larger than the all-75 flag, the premium sits with the most oversubscribed "
      "schools; a positive 1-2 km band means the premium extends beyond 1 km (MOE's second priority band).")
