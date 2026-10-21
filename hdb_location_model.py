"""Add location to the HDB price model and back-test it (train 2001-2019, test 2020-2026).

Needs in hdb_data/:
  hdb_resale_all.csv               from hdb_resale_1990_2026.py
  macro_annual.csv                 from hdb_drivers_model.py (income, bto, ...)
  hdb_block_lookup_from_V3F.csv    your block lookup (one row per block + street)
  hdb_block_lookup_filled.csv      optional: the lookup with demolished and new blocks filled (used if present)
  mrt_stations_corrected.csv       one row per station: announcement, opening, coordinates

Each sale is joined to its block by block + street_name. MRT features are rebuilt for the
sale's own month, so a station only counts once it has opened (or been announced):
  mrt_open_km   distance to the nearest station already open in the sale month
  mrt_new_gain  how much closer the nearest ANNOUNCED-but-not-open station is (0 if none is closer)
  stage_early / stage_late   that announced station is in the first / second half of its
                             announcement-to-opening period (your midpoint rule)

Writes hdb_location.js (model D refitted on all years + every block + every station) for
hdb-future-price.html, which adds it to the driver list as "Income + BTO lag 4 + location".
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

OUT = Path("hdb_data")
TRAIN_FROM, TEST_FROM, BASE_TOWN = 2001, 2020, "ANG MO KIO"
CAP_KM = 3.0                     # beyond 3 km, another km to the MRT changes little

norm = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\s+", " ", regex=True)

# ---------------------------------------------------------------- sales + last year's drivers
hdb = pd.read_csv(OUT / "hdb_resale_all.csv", low_memory=False)
hdb = hdb[hdb["year"] >= TRAIN_FROM].copy()
ends = hdb["storey_range"].str.split(" TO ", expand=True).astype(int)
hdb["storey"] = (ends[0] + ends[1]) / 2
hdb["price_k"] = hdb["resale_price"] / 1000
hdb["date"] = pd.to_datetime(hdb["month"].str[:7])
macro = pd.read_csv(OUT / "macro_annual.csv", index_col="year")
hdb["income_k"] = (hdb["year"] - 1).map(macro["income"]) / 1000          # year Y sale <- year Y-1 income
hdb["bto4_k"] = (hdb["year"] - 4).map(macro["bto"]) / 1000                # BTO launched 4 years earlier
hdb["flat_type"] = norm(hdb["flat_type"]).str.replace("MULTI GENERATION", "MULTI-GENERATION")
fm = norm(hdb["flat_model"])
top = fm.value_counts()
hdb["flat_model"] = fm.where(fm.map(top) >= 2000, "OTHER")              # rare models grouped

# ---------------------------------------------------------------- join the block lookup
LOOKUP = OUT / "hdb_block_lookup_filled.csv"          # from fill_missing_blocks.py, if you ran it
if not LOOKUP.exists():
    LOOKUP = OUT / "hdb_block_lookup_from_V3F.csv"
print("Block lookup:", LOOKUP)
blk = pd.read_csv(LOOKUP, dtype={"postal_code": str}, low_memory=False)
blk["block"], blk["street_name"] = norm(blk["block"]), norm(blk["street_name"])
blk = blk.drop_duplicates(["block", "street_name"])
blk = blk.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
blk["bid"] = blk.index
hdb["block"], hdb["street_name"] = norm(hdb["block"]), norm(hdb["street_name"])
hdb = hdb.merge(blk[["block", "street_name", "bid", "latitude", "longitude", "postal_code",
                     "dist_to_cbd_km", "dist_to_mall_km",
                     "dist_to_nearest_high_demand_primary_school_km",
                     "within_1km_high_demand_primary_school_flag"]],
                on=["block", "street_name"], how="left")
matched = hdb["bid"].notna()
print(f"\nMatched to a geocoded block: {matched.sum():,} of {len(hdb):,} sales ({matched.mean():.1%})")
by_year = hdb.groupby("year")["bid"].apply(lambda s: s.notna().mean())
print("Match rate by year (lowest 5):", by_year.sort_values().head(5).round(3).to_dict())
miss = hdb.loc[~matched].groupby(["block", "street_name"]).size().sort_values(ascending=False)
miss.rename("sales").to_csv(OUT / "unmatched_blocks.csv")
print(f"{len(miss):,} block+street pairs not found -> hdb_data/unmatched_blocks.csv (top 5 below)")
print(miss.head().to_string())
hdb = hdb[matched].copy()
hdb["bid"] = hdb["bid"].astype(int)

# ---------------------------------------------------------------- MRT at the sale date
st = pd.read_csv(OUT / "mrt_stations_corrected.csv").dropna(subset=["latitude", "longitude"])
st_ann = pd.to_datetime(st["announcement_date"]).values
st_opn = pd.to_datetime(st["opening_date"]).values
st_mid = st_ann + (st_opn - st_ann) / 2

def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))

dist = haversine(blk["latitude"].values[:, None], blk["longitude"].values[:, None],
                 st["latitude"].values[None, :], st["longitude"].values[None, :])   # blocks x stations, km

feat = {c: np.full(len(hdb), np.nan) for c in ["mrt_open_km", "mrt_new_gain", "stage_early", "stage_late"]}
idx = {d: np.where(hdb["date"].values == d)[0] for d in np.unique(hdb["date"].values)}
for d, rows in idx.items():
    b = hdb["bid"].values[rows]
    is_open = st_opn <= d
    is_ann = (st_ann <= d) & ~is_open
    d_open = np.where(is_open, dist[b], np.inf).min(axis=1)
    d_ann = np.where(is_ann, dist[b], np.inf)
    j = d_ann.argmin(axis=1)
    near_ann = d_ann[np.arange(len(b)), j]
    closer = near_ann < d_open
    feat["mrt_open_km"][rows] = np.minimum(d_open, CAP_KM)
    feat["mrt_new_gain"][rows] = np.where(closer, np.minimum(d_open, CAP_KM) - np.minimum(near_ann, CAP_KM), 0.0)
    late = st_mid[j] <= d
    feat["stage_early"][rows] = (closer & ~late).astype(float)
    feat["stage_late"][rows] = (closer & late).astype(float)
for c, v in feat.items():
    hdb[c] = v

# quick sanity check against your V3F problem towns
chk = hdb[(hdb["year"] == 2010) & hdb["town"].isin(["JURONG EAST", "CLEMENTI", "PASIR RIS", "TAMPINES", "WOODLANDS", "PUNGGOL"])]
print("\n2010 median km to nearest OPEN MRT (corrected stations):")
print(chk.groupby("town")["mrt_open_km"].median().round(3).to_string())

# ---------------------------------------------------------------- back-test
BASE = ["floor_area_sqm", "flat_age", "storey", "income_k", "bto4_k"]
LOC = ["dist_to_cbd_km", "dist_to_mall_km", "dist_to_nearest_high_demand_primary_school_km",
       "within_1km_high_demand_primary_school_flag"]
MRT = ["mrt_open_km", "mrt_new_gain", "stage_early", "stage_late"]
hdb = hdb.dropna(subset=BASE + LOC + MRT)
# Lease-decay curve measured from past sales: one extra slope from every bend age onwards.
# age_over_40 = years past 40 (0 before 40), so the price can fall faster after 40 than before it.
AGE_KNOTS = [10, 15, 20, 25, 30, 35, 40, 45, 50, 55]
AGE = [f"age_over_{k}" for k in AGE_KNOTS]
for k, c in zip(AGE_KNOTS, AGE):
    hdb[c] = (hdb["flat_age"] - k).clip(lower=0)

def design(cols, flat=False):
    parts = [hdb[cols], pd.get_dummies(hdb["town"], dtype=float).drop(columns=BASE_TOWN)]
    if flat:
        parts += [pd.get_dummies(hdb["flat_type"], prefix="type", dtype=float).drop(columns="type_4 ROOM"),
                  pd.get_dummies(hdb["flat_model"], prefix="model", dtype=float).drop(columns="model_MODEL A")]
    return pd.concat(parts, axis=1)

MODELS = {   # name: (columns, flat type/model dummies, log price)
    "A  income + BTO lag 4 (current best)": (BASE, False, False),
    "B  + flat type & model":                (BASE, True, False),
    "C  + CBD, mall, school":                (BASE + LOC, True, False),
    "D  + MRT at sale date":                 (BASE + LOC + MRT, True, False),
    "E  D on log price":                     (BASE + LOC + MRT, True, True),
    "F  D + lease-decay curve":              (BASE + LOC + MRT + AGE, True, False),
}
y = hdb["price_k"]
tr, te = hdb["year"] < TEST_FROM, hdb["year"] >= TEST_FROM
res, coefs, per_year = [], {}, {}
for name, (cols, flat, log) in MODELS.items():
    X = design(cols, flat)
    m = LinearRegression().fit(X[tr], np.log(y[tr]) if log else y[tr])
    p = m.predict(X[te])
    p = np.exp(p) if log else p
    e = p - y[te]
    res.append({"model": name, "n_test": int(te.sum()),
                "MAE_k": round(float(np.abs(e).mean()), 1),
                "RMSE_k": round(float(np.sqrt((e ** 2).mean())), 1),
                "MAPE_%": round(float((np.abs(e) / y[te]).mean() * 100), 1),
                "bias_k": round(float(e.mean()), 1)})
    per_year[name[:1]] = pd.Series(np.abs(e).values, index=hdb.loc[te, "year"].values).groupby(level=0).mean()
    coefs[name[:1]] = pd.Series(m.coef_, index=X.columns)

res = pd.DataFrame(res)
print("\nBack-test, test years 2020-2026 (same matched sales for every model):")
print(res.to_string(index=False))
print("\nMAE by test year, $k:")
print(pd.DataFrame(per_year).round(1).to_string())
show = BASE + LOC + MRT
print("\nCoefficients, model D ($k per unit; distances in km):")
print(coefs["D"].reindex(show).round(2).to_string())
print("\nCoefficients, model F, lease-decay part ($k per extra year past each bend):")
print(coefs["F"].reindex(["flat_age"] + AGE).round(2).to_string())
print("\nCoefficients, model E (x100 = % change in price per unit):")
print((coefs["E"].reindex(show) * 100).round(2).to_string())
res.to_csv(OUT / "location_backtest.csv", index=False)
pd.DataFrame(coefs).to_csv(OUT / "location_coefs.csv")
print("\nSaved hdb_data/location_backtest.csv and hdb_data/location_coefs.csv")

# ---------------------------------------------------------------- the age curve, measured from past sales
def curve(c):
    """price change from age 0 at each age, and the cost of each year, from a fitted coefficient series"""
    ages = np.arange(0, 71)
    v = c["flat_age"] * ages + sum(c[a] * np.clip(ages - k, 0, None) for k, a in zip(AGE_KNOTS, AGE))
    return pd.Series(v, index=ages)

full = {}
for name, data in (("all years", hdb), ("2017+ only", hdb[hdb["year"] >= 2017])):
    hdb_bak = hdb; hdb = data                        # design() reads the global hdb
    Xc = design(BASE + LOC + MRT + AGE, True)
    full[name] = curve(pd.Series(LinearRegression().fit(Xc, data["price_k"]).coef_, index=Xc.columns))
    hdb = hdb_bak
lin = coefs["D"]["flat_age"]
tab = pd.DataFrame({"age": range(0, 71, 5)})
for name, cv in full.items():
    tab[f"vs new, {name}"] = tab["age"].map(cv).round(0)
    tab[f"cost/yr next 5, {name}"] = tab["age"].map(lambda a: (cv[min(a + 5, 70)] - cv[a]) / 5).round(1)
tab["straight line (D)"] = (tab["age"] * lin).round(0)
print(f"\nAge curve measured from past sales ($k, same flat, same place, same market). Oldest flat sold: {int(hdb['flat_age'].max())} yrs")
print("(ages above the oldest sold continue the last slope)")
print(tab.to_string(index=False))

# bias by age, fitted on all years: straight line (D) vs curve (F)
band = pd.cut(hdb["flat_age"], [-1, 9, 19, 29, 39, 49, 99], labels=["0-9", "10-19", "20-29", "30-39", "40-49", "50+"])
bt_age = {}
for k in ("D", "F"):
    cols_k, flat_k, _ = [v for n, v in MODELS.items() if n.startswith(k)][0]
    Xk = design(cols_k, flat_k)
    e = LinearRegression().fit(Xk, y).predict(Xk) - y
    bt_age[f"bias {k}"] = e.groupby(band, observed=True).mean()
    bt_age[f"MAE {k}"] = e.abs().groupby(band, observed=True).mean()
print("\nError by flat age, all years ($k; + bias = model too high):")
print(pd.DataFrame(bt_age).round(1).to_string())

# ---------------------------------------------------------------- hdb_location.js for the future-price page
# Model D, back-test in the same shape as hdb_drivers.js, then refitted on all years.
best = "F  D + lease-decay curve" if res.set_index("model").loc["F  D + lease-decay curve", "MAE_k"] <= \
    res.set_index("model").loc["D  + MRT at sale date", "MAE_k"] else "D  + MRT at sale date"
print(f"\nPage model: {best}")
cols, flat, _ = MODELS[best]
X = design(cols, flat)
bt = LinearRegression().fit(X[tr], y[tr])
fit_tr, pred = bt.predict(X[tr]), bt.predict(X[te])
err = pred - y[te]
per_year = (pd.DataFrame({"year": hdb.loc[te, "year"].values, "pred": pred, "err": err.values})
            .groupby("year").agg(pred=("pred", "mean"), mae=("err", lambda e: e.abs().mean()),
                                 rmse=("err", lambda e: np.sqrt((e ** 2).mean())), bias=("err", "mean"))
            .round(1).reset_index())
m = LinearRegression().fit(X, y)
fit_all = m.predict(X)
coef = dict(zip(X.columns, m.coef_))
r4 = lambda v: round(float(v), 4)
LOCCOLS = LOC + MRT
model = {
    "label": "Income + BTO lag 4 + location (your block)", "cols": ["income_k", "bto4_k"], "slider": "bto", "loc": True,
    "beta": round(float(m.intercept_), 3),
    # same keys as the other drivers: flat columns, driver columns, towns
    "coef": {c: r4(v) for c, v in coef.items() if c in BASE or not (c.startswith("type_") or c.startswith("model_") or c in LOCCOLS or c in AGE)},
    "age_coef": {str(k): r4(coef[a]) for k, a in zip(AGE_KNOTS, AGE) if a in coef},   # extra $k per year past each bend age
    "max_age_sold": int(hdb["flat_age"].max()),
    "loc_coef": {c: r4(coef[c]) for c in LOCCOLS},
    "type_coef": {c[5:]: r4(v) for c, v in coef.items() if c.startswith("type_")} | {"4 ROOM": 0.0},
    "model_coef": {c[6:]: r4(v) for c, v in coef.items() if c.startswith("model_")} | {"MODEL A": 0.0},
    "r2": round(float(m.score(X, y)), 3), "n": int(len(hdb)),
    "period": f"{hdb['month'].min()[:7]} to {hdb['month'].max()[:7]}",
    "backtest": {"train": f"{int(hdb.loc[tr, 'year'].min())}-{TEST_FROM - 1}", "test": f"{TEST_FROM}-{int(hdb['year'].max())}",
                 "train_mae": round(float(np.abs(fit_tr - y[tr]).mean()), 1),
                 "train_rmse": round(float(np.sqrt(((fit_tr - y[tr]) ** 2).mean())), 1),
                 "mae": round(float(np.abs(err).mean()), 1), "rmse": round(float(np.sqrt((err ** 2).mean())), 1),
                 "mape": round(float((np.abs(err) / y[te]).mean() * 100), 1),
                 "r2": round(float(1 - (err ** 2).sum() / ((y[te] - y[te].mean()) ** 2).sum()), 3),
                 "bias": round(float(err.mean()), 1), "years": per_year.values.tolist()},
    "yearly": hdb.assign(fit=fit_all).groupby("year")[["price_k", "fit"]].mean().round(1).reset_index().values.tolist(),
}
sales = hdb.groupby("bid").size()
bl = blk.copy()
bl["sales"] = bl["bid"].map(sales).fillna(0).astype(int)
bl["approx"] = bl.get("fill_note", pd.Series("", index=bl.index)).fillna("").str.contains("approx").astype(int)
num = lambda c, d: bl[c].astype(float).round(d)
blocks = pd.DataFrame({"b": bl["block"], "s": bl["street_name"], "t": bl["town"], "la": num("latitude", 5), "lo": num("longitude", 5),
                       "cbd": num("dist_to_cbd_km", 3), "mall": num("dist_to_mall_km", 3),
                       "sch": num("dist_to_nearest_high_demand_primary_school_km", 3),
                       "s1": bl["within_1km_high_demand_primary_school_flag"].fillna(0).astype(float).astype(int),
                       "ax": bl["approx"], "n": bl["sales"],
                       "mall_name": bl["nearest_mall"].fillna(""),
                       "sch_name": bl["nearest_high_demand_primary_school"].fillna("")}).dropna(subset=["cbd", "mall", "sch"])
towns_ok = set(hdb["town"].unique())
blocks = blocks[blocks["t"].isin(towns_ok)]
dec = lambda s: (pd.to_datetime(s).dt.year + (pd.to_datetime(s).dt.dayofyear - 1) / 365.25).round(3)
stations = pd.DataFrame({"name": st["station"], "lines": st["lines"], "la": st["latitude"].round(5), "lo": st["longitude"].round(5),
                         "ann": dec(st["announcement_date"]), "open": dec(st["opening_date"])})
loc_out = {"model": model, "cap_km": CAP_KM,
           "blocks": blocks.values.tolist(), "block_cols": list(blocks.columns),
           "stations": stations.values.tolist(),
           "flat_types": sorted(hdb["flat_type"].unique()), "flat_models": sorted(hdb["flat_model"].unique())}
Path("hdb_location.js").write_text("window.HDB_LOCATION = " + json.dumps(loc_out, separators=(",", ":")) + ";\n")
print(f"Saved hdb_location.js: model {best[:1]} (MAE {model['backtest']['mae']}k), {len(blocks):,} blocks, {len(stations)} stations, "
      f"{Path('hdb_location.js').stat().st_size / 1e6:.1f} MB")
