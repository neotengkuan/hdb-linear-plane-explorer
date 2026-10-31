"""Date-gated malls and popular primary schools in model S  (an experiment; the page model is not changed)

Model S measures, for every sale, the distance to the nearest mall and to the nearest popular primary school, and a
0/1 flag for a popular school within 1 km. Those come from the block lookup, which uses TODAY's malls and schools for
every sale since 2000: a 2005 sale near Westwood Primary (opened 2013) counts the school before it existed.

This test rebuilds the three columns sale by sale, counting a mall or school only from the month it existed at its
home site (like the MRT columns, which already count a station only once it opened):
  malls_dated.csv         opening month of each mall (and closures: e.g. Century Square Sep 2017 - Jun 2018)
  school_home_sites.csv   the month each popular school started at its HOME site; holding sites used during
                          rebuilding are ignored (MOE measures the 1 km rule from the school's registered site)

Candidates (same rule as every other test, set before the run):
  S    the page model (lookup columns, undated)
  S0   S with the three columns recomputed here from mall_school_locations.csv, UNDATED (the fair comparison:
       same positions and the same straight-line distance as the dated versions)
  S1   S0 with malls and all 77 popular schools DATED
  S2   S1 but only the schools at their home site before 2000 (51): the long-established popular schools.
       Popularity is taken from today's lists (MOE publishes no ranking by year); if S1 and S2 give similar school
       coefficients and errors, using today's list makes little difference.
Time-series cross-validation on 2015-2019 (each year predicted from the years before it); a candidate replaces S0 only
if it beats it by PREFER_MARGIN ($0.5k) on the validation mean. Then the 2020-2026 benchmark is scored once.

Needs in hdb_data/: mall_school_locations.csv (check_block_lookup.py), malls_dated.csv, school_home_sites.csv.
Runs hdb_location_model.py unchanged first (same sales, same features), about 6-8 minutes, then a few more.
Prints only; nothing is written.
    conda activate dsai-m3
    python hdb_dated_location_test.py
"""
import runpy
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

OUT = Path("hdb_data")
MALL, SCH, FLAG = "dist_to_mall_km", "dist_to_nearest_high_demand_primary_school_km", "within_1km_high_demand_primary_school_flag"

print("Running hdb_location_model.py (unchanged) to build the sales and features ...")
g = runpy.run_path("hdb_location_model.py", run_name="dated_location")
hdb, design, ALL = g["hdb"], g["design"], g["ALL"]
VAL_YEARS, TEST_FROM, MARGIN = g["VAL_YEARS"], g["TEST_FROM"], g["PREFER_MARGIN"]
skey = next(n for n in ALL if n.startswith("S"))
scols, sflat, _ = ALL[skey]
for c in (MALL, SCH, FLAG):
    assert c in scols, f"model S has no {c} column"

# ---------------------------------------------------------------- positions and dates
loc = pd.read_csv(OUT / "mall_school_locations.csv").dropna(subset=["lat", "lon"])
malls_d = pd.read_csv(OUT / "malls_dated.csv")
schools_d = pd.read_csv(OUT / "school_home_sites.csv")
key = lambda s: s.astype(str).str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def month(v):
    """'2019-08-30', '2014-12' or '1997' -> first day of that month (a year alone counts from January)"""
    if pd.isna(v) or str(v).strip() == "":
        return pd.NaT
    s = str(v).strip()
    s = s[:7] if len(s) >= 7 and s[4] == "-" else s[:4] + "-01"
    return pd.Timestamp(s + "-01")


M = loc[loc["kind"] == "mall"].copy()
Sc = loc[loc["kind"] == "school"].copy()
M["k"], Sc["k"] = key(M["name"]), key(Sc["name"])
malls_d["k"], schools_d["k"] = key(malls_d["name"]), key(schools_d["name"])
M = M.merge(malls_d[["k", "opened", "closed", "reopened", "confidence"]], on="k", how="left")
Sc = Sc.merge(schools_d[["k", "home_site_from_ym", "new_site_after_2000", "confidence"]], on="k", how="left")
for name, d, col in (("malls", M, "opened"), ("schools", Sc, "home_site_from_ym")):
    miss = d.loc[d[col].isna(), "name"].tolist()
    print(f"\n{len(d)} {name} with a position; {len(d) - len(miss)} have a date"
          + (f"; NO DATE (counted as always there): {miss}" if miss else ""))
M["open_m"] = M["opened"].map(month)
M["close_m"] = M["closed"].map(month)
M["reopen_m"] = M["reopened"].map(month)
# a reopening only ends a closure if it comes after it (some 'reopened' entries are older renamings)
M.loc[M["reopen_m"] <= M["close_m"], "reopen_m"] = pd.NaT
Sc["open_m"] = Sc["home_site_from_ym"].map(month)
Sc["est"] = Sc["new_site_after_2000"].astype(str).str.lower().eq("no")
print(f"Schools at their home site before 2000 (used in S2): {int(Sc['est'].sum())} of {len(Sc)}")
print("\nMalls and schools counted only from a date after January 2000:")
late = pd.concat([M.loc[M["open_m"] > "2000-01-01", ["name", "open_m"]].assign(kind="mall"),
                  Sc.loc[Sc["open_m"] > "2000-01-01", ["name", "open_m"]].assign(kind="school")]).sort_values("open_m")
print(late.assign(open_m=late["open_m"].dt.strftime("%Y-%m")).to_string(index=False))


def km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


blk = hdb[["bid", "latitude", "longitude"]].drop_duplicates("bid").set_index("bid").sort_index()
pos = pd.Series(np.arange(len(blk)), index=blk.index)
dM = km(blk["latitude"].values[:, None], blk["longitude"].values[:, None], M["lat"].values[None, :], M["lon"].values[None, :])
dS = km(blk["latitude"].values[:, None], blk["longitude"].values[:, None], Sc["lat"].values[None, :], Sc["lon"].values[None, :])
b = pos[hdb["bid"].values].values                       # each sale's row in the block x place tables

# ---------------------------------------------------------------- undated (S0) and dated (S1, S2) columns, sale by sale
hdb["mall_u"] = dM[b].min(axis=1)
hdb["sch_u"] = dS[b].min(axis=1)
hdb["flag_u"] = (hdb["sch_u"] <= 1.0).astype(float)
cols = {c: np.full(len(hdb), np.nan) for c in ("mall_d", "sch_d", "flag_d", "sch_e", "flag_e")}
dates = hdb["date"].values
for d in np.unique(dates):
    rows = np.where(dates == d)[0]
    ts = pd.Timestamp(d)
    closed = (M["close_m"].notna() & (M["close_m"] <= ts) & (M["reopen_m"].isna() | (M["reopen_m"] > ts))).values
    m_ok = (M["open_m"].isna() | (M["open_m"] <= ts)).values & ~closed
    s_ok = (Sc["open_m"].isna() | (Sc["open_m"] <= ts)).values
    e_ok = s_ok & Sc["est"].values
    br = b[rows]
    cols["mall_d"][rows] = np.where(m_ok, dM[br], np.inf).min(axis=1)
    sd = np.where(s_ok, dS[br], np.inf).min(axis=1)
    se = np.where(e_ok, dS[br], np.inf).min(axis=1)
    cols["sch_d"][rows], cols["flag_d"][rows] = sd, (sd <= 1.0).astype(float)
    cols["sch_e"][rows], cols["flag_e"][rows] = se, (se <= 1.0).astype(float)
for c, v in cols.items():
    hdb[c] = v

print("\nRecomputed (undated) columns vs the lookup's columns, all sales:")
print(f"  mall km:   median lookup {hdb[MALL].median():.3f}, recomputed {hdb['mall_u'].median():.3f}, "
      f"correlation {np.corrcoef(hdb[MALL], hdb['mall_u'])[0, 1]:.3f}")
print(f"  school km: median lookup {hdb[SCH].median():.3f}, recomputed {hdb['sch_u'].median():.3f}, "
      f"correlation {np.corrcoef(hdb[SCH], hdb['sch_u'])[0, 1]:.3f}")
print(f"  1 km flag: same for {(hdb[FLAG].fillna(0).values == hdb['flag_u'].values).mean():.1%} of sales")
yr = hdb["year"].values
chg = pd.DataFrame({"year": yr,
                    "mall_farther": hdb["mall_d"].values > hdb["mall_u"].values + 1e-9,
                    "flag_lost": (hdb["flag_u"].values == 1) & (hdb["flag_d"].values == 0),
                    "flag_lost_S2": (hdb["flag_u"].values == 1) & (hdb["flag_e"].values == 0)})
print("\nSales changed by dating, by year (share of that year's sales):")
t = chg.groupby("year")[["mall_farther", "flag_lost", "flag_lost_S2"]].mean().mul(100).round(1)
print(t[t.sum(axis=1) > 0].to_string())
print(f"All years: nearest mall farther for {chg['mall_farther'].mean():.1%} of sales; 1 km school flag lost for "
      f"{chg['flag_lost'].mean():.1%} (S1) and {chg['flag_lost_S2'].mean():.1%} (S2)")

# ---------------------------------------------------------------- the candidates
rep = lambda m, s, f: [{MALL: m, SCH: s, FLAG: f}.get(c, c) for c in scols]
CANDS = {"S   page model (lookup, undated)": scols,
         "S0  recomputed, undated": rep("mall_u", "sch_u", "flag_u"),
         "S1  dated malls + 77 dated schools": rep("mall_d", "sch_d", "flag_d"),
         "S2  dated malls + 51 schools there before 2000": rep("mall_d", "sch_e", "flag_e")}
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
ref = "S0  recomputed, undated"
best = means.drop("S   page model (lookup, undated)").idxmin()
chosen = best if best != ref and means[ref] - means[best] >= MARGIN else ref
print(f"\nBest dated validation mean: {best.split()[0]} ${means[best]:.1f}k; S0 ${means[ref]:.1f}k "
      f"(a dated model must beat S0 by ${MARGIN}k). Chosen: {chosen.split()[0]}")

rows = []
for name in CANDS:
    p, m = pred[name][TEST_FROM]
    e = p - y[m]
    rows.append({"model": name, "cv_mean_k": means[name], "test_mae_k": round(float(np.abs(e).mean()), 1),
                 "test_rmse_k": round(float(np.sqrt((e ** 2).mean())), 1),
                 "test_mape_pct": round(float((np.abs(e) / y[m]).mean() * 100), 1), "test_bias_k": round(float(e.mean()), 1)})
print(f"\nOut-of-time benchmark {TEST_FROM}-{int(yr.max())}, scored once (the choice above was made before this):")
print(pd.DataFrame(rows).to_string(index=False))

# ---------------------------------------------------------------- what each learned (all sales)
print("\nLocation coefficients, trained on all sales ($k per km to the nearest mall / school; $k for the 1 km flag):")
for name, cc in CANDS.items():
    Xa = design(cc, sflat, hdb)
    c = pd.Series(LinearRegression().fit(Xa, y).coef_, index=Xa.columns)
    m_, s_, f_ = [k for k in cc if k in (MALL, "mall_u", "mall_d")][0], [k for k in cc if k in (SCH, "sch_u", "sch_d", "sch_e")][0], \
        [k for k in cc if k in (FLAG, "flag_u", "flag_d", "flag_e")][0]
    print(f"  {name:<48} mall {c[m_]:+7.2f}   school {c[s_]:+7.2f}   1 km flag {c[f_]:+7.2f}")
    del Xa
print("\nReading: S0 vs S shows the effect of recomputing the distances (positions and straight-line km); S1 vs S0 the "
      "effect of dating; S2 vs S1 whether today's list of popular schools matters (similar = little difference).")
