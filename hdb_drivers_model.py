"""
HDB future price with one "driver" at a time, for the dropdown on hdb-future-price.html.

Every model:  price = beta + area + age + storey + town + driver(s) from LAST year
  income       median monthly household income (SingStat)
  ppi          URA private residential price index, All Residential (yearly average)
  gdp          real GDP per person, chained 2015 dollars (SingStat)
  income_rate  income + SORA interest rate (MAS, yearly average)

Each model is back-tested the same way: trained on 2001-2019 sales (interest rate: from
2006, SORA starts 2005), tested on the 2020-2026 sales it never saw. MAE (average miss per sale) is the fair comparison.

Also saves hdb_data/macro_annual.csv: one row per year with every driver
(the table that would go into BigQuery).

Needs hdb_data/hdb_resale_all.csv from hdb_resale_1990_2026.py.
    conda activate dsai-m3
    python hdb_drivers_model.py
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score

OUT = Path("hdb_data")
API = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/{}"
TEST_FROM = 2020
TRAIN_FROM = 2001       # same start for every model (income starts 2000, used from 2001 sales)
BASE_TOWN = "ANG MO KIO"
SOURCES = {   # name: (data.gov.sg dataset id, cached file)
    "income": ("d_6d878eb9c5a47f54fee7ce496f681e8d", "income_key_indicators.csv"),
    "ppi":    ("d_97f8a2e995022d311c6c68cfda6d034c", "private_ppi_quarterly.csv"),
    "gdp":    ("d_c43f61819c32009f2e86c29b0550e7fc", "gdp_per_capita_annual.csv"),
    "rate":   ("d_5fe5a4bb4a1ecc4d8a56a095832e2b24", "interest_rates_monthly.csv"),
}


# ------------------------------------------------------------------ 1. download (once, then cached)
def call(ds, action):
    for _ in range(6):
        r = requests.get(API.format(ds, action), timeout=60)
        if r.status_code == 429:
            time.sleep(30)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"{action} kept hitting the rate limit for {ds}")


def get(name):
    ds, file = SOURCES[name]
    path = OUT / file
    if not path.exists():
        print(f"downloading {name} ({ds}) ...")
        call(ds, "initiate-download")
        for attempt in range(12):
            time.sleep(15)
            data = call(ds, "poll-download").get("data", {})
            if data.get("url"):
                pd.read_csv(data["url"]).to_csv(path, index=False)
                break
        else:
            raise RuntimeError(f"no download link for {name}")
        time.sleep(15)                                  # stay under the free rate limit
    return pd.read_csv(path)


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def wide_row(df, starts):
    """One row of a wide SingStat table (a column per year or month) -> long table."""
    lab = df.columns[0]
    hit = df[df[lab].astype(str).str.strip().str.lower().str.startswith(starts.lower())]
    if hit.empty:
        raise SystemExit(f"row starting '{starts}' not found; rows are:\n" + "\n".join(df[lab].astype(str)))
    s = hit.iloc[0].drop(lab)
    return pd.DataFrame({"col": s.index.astype(str), "value": num(s)})


# ------------------------------------------------------------------ 2. one row per year
inc = wide_row(get("income"), "Median Monthly Household Employment Income Including Employer CPF")
inc["year"] = inc["col"].str[:4].astype(int)
income = inc.groupby("year")["value"].mean().rename("income")            # $ per month

p = get("ppi")
p = p[p["property_type"].astype(str).str.lower() == "all residential"]
p["year"] = p["quarter"].astype(str).str[:4].astype(int)
ppi = num(p["index"]).groupby(p["year"]).mean().rename("ppi")              # index, 2009-Q1 = 100

g = wide_row(get("gdp"), "Per Capita GDP In Chained")
g["year"] = g["col"].str[:4].astype(int)
gdp = g.groupby("year")["value"].mean().rename("gdp")                     # $ per person

r = wide_row(get("rate"), "Singapore Overnight Rate Average")
r["year"] = r["col"].str[:4].astype(int)
rate = r.dropna().groupby("year")["value"].mean().rename("rate")          # % a year

macro = pd.concat([income, ppi, gdp, rate], axis=1).sort_index()
macro = macro[macro.index >= 1989].round(3)
macro.index.name = "year"
macro.to_csv(OUT / "macro_annual.csv")
print("\nOne row per year (each sale uses the PREVIOUS year's row):")
print(macro.to_string())

# ------------------------------------------------------------------ 3. sales + last year's drivers
hdb = pd.read_csv(OUT / "hdb_resale_all.csv",
                  usecols=["month", "year", "town", "storey_range", "floor_area_sqm", "flat_age", "resale_price"])
ends = hdb["storey_range"].str.split(" TO ", expand=True).astype(int)
hdb["storey"] = (ends[0] + ends[1]) / 2
hdb["price_k"] = hdb["resale_price"] / 1000
lagged = macro.copy()
lagged.index = lagged.index + 1                                            # year Y sale <- year Y-1 values
hdb = hdb.join(lagged, on="year")
hdb["income_k"] = hdb["income"] / 1000
hdb["gdp_k"] = hdb["gdp"] / 1000

DRIVERS = {   # key: (label, driver columns, the series the user's slider moves)
    "income":      ("Income",                 ["income_k"],          "income"),
    "ppi":         ("Private PPI",            ["ppi"],               "ppi"),
    "gdp":         ("Real GDP per person",    ["gdp_k"],             "gdp"),
    "income_rate": ("Income + interest rate", ["income_k", "rate"],  "rate"),
}
BASE = ["floor_area_sqm", "flat_age", "storey"]
test_years = sorted(hdb.loc[hdb["year"] >= TEST_FROM, "year"].unique())
models, rows = {}, []
for key, (label, cols, slider) in DRIVERS.items():
    df = hdb[hdb["year"] >= TRAIN_FROM].dropna(subset=cols)
    X = pd.concat([df[BASE + cols], pd.get_dummies(df["town"], dtype=float).drop(columns=BASE_TOWN)], axis=1)
    y = df["price_k"]
    tr, te = df["year"] < TEST_FROM, df["year"] >= TEST_FROM
    bt = LinearRegression().fit(X[tr], y[tr])
    fit_tr, pred = bt.predict(X[tr]), bt.predict(X[te])
    err = pred - y[te]                                                     # + = model too high
    bt_m = {"train_mae": round(mean_absolute_error(y[tr], fit_tr), 1),    # on the years it learned from
            "train_rmse": round(float(np.sqrt(np.mean((fit_tr - y[tr]) ** 2))), 1),
            "mae": round(float(np.mean(np.abs(err))), 1),                 # average miss, $k
            "rmse": round(float(np.sqrt(np.mean(err ** 2))), 1),          # big misses count more, $k
            "mape": round(float(np.mean(np.abs(err) / y[te]) * 100), 1),  # average miss as % of price
            "r2": round(r2_score(y[te], pred), 3), "bias": round(float(err.mean()), 1)}
    per_year = (pd.DataFrame({"year": df.loc[te, "year"], "pred": pred, "err": err})
                .groupby("year").agg(pred=("pred", "mean"), mae=("err", lambda e: e.abs().mean()),
                                     rmse=("err", lambda e: np.sqrt((e ** 2).mean())), bias=("err", "mean"))
                .round(1).reset_index())
    m = LinearRegression().fit(X, y)
    fit_all = m.predict(X)
    yearly = df.assign(fit=fit_all).groupby("year")[["price_k", "fit"]].mean().round(1).reset_index()
    models[key] = {
        "label": label, "cols": cols, "slider": slider,
        "beta": round(m.intercept_, 3), "coef": {c: round(v, 4) for c, v in zip(X.columns, m.coef_)},
        "r2": round(m.score(X, y), 3), "n": len(df), "period": f"{df['month'].min()[:7]} to {df['month'].max()[:7]}",
        "mae_all": round(mean_absolute_error(y, fit_all), 1), "rmse_all": round(float(np.sqrt(np.mean((fit_all - y) ** 2))), 1),
        "backtest": {"train": f"{df.loc[tr, 'year'].min()}-{TEST_FROM - 1}", "test": f"{TEST_FROM}-{df['year'].max()}",
                     **bt_m, "years": per_year.values.tolist()},          # years: [year, mean pred, MAE, RMSE, bias]
        "yearly": yearly.values.tolist()}
    rows.append((label, models[key], [float(round(m.coef_[list(X.columns).index(c)], 3)) for c in cols], per_year))

print(f"\nBack-test: trained on earlier years, every model tested on the same {TEST_FROM}-{max(test_years)} sales ($k)")
print(f"  {'driver':24} {'train':9} {'trainMAE':>8} {'trainRMSE':>9} | {'MAE':>6} {'RMSE':>6} {'MAPE%':>6} {'R2':>6} {'bias':>7} | driver coef")
for label, mm, dc, _ in rows:
    b = mm["backtest"]
    print(f"  {label:24} {b['train']:9} {b['train_mae']:8} {b['train_rmse']:9} | {b['mae']:6} {b['rmse']:6} {b['mape']:6} {b['r2']:6} {b['bias']:+7} | {dc}")
print("\nBack-test by year (MAE / RMSE, $k):")
yrs = rows[0][3]["year"].tolist()
print(f"  {'driver':24} " + " ".join(f"{y:>13}" for y in yrs))
for label, _, _, py in rows:
    d = {int(r.year): f"{r.mae:.0f} / {r.rmse:.0f}" for r in py.itertuples()}
    print(f"  {label:24} " + " ".join(f"{d.get(y, '-'):>13}" for y in yrs))

# ------------------------------------------------------------------ 4. growth rates for the sliders
def cagr(s, n):
    s = s.dropna()
    last = s.index.max()
    return float(round(((s[last] / s[last - n]) ** (1 / n) - 1) * 100, 2)) if (last - n) in s.index else None

series = {}
for name in ["income", "ppi", "gdp", "rate"]:
    s = macro[name].dropna()
    series[name] = {"values": [[int(y), float(v)] for y, v in s.items()],
                    "cagr": {f"{n}y": cagr(s, n) for n in (5, 10, 20) if cagr(s, n) is not None},
                    "avg10": round(float(s[s.index > s.index.max() - 10].mean()), 3)}
    print(f"{name:7} {int(s.index.min())}-{int(s.index.max())}  last {s.iloc[-1]:,.2f}  growth/yr {series[name]['cagr']}")

out = {"models": models, "series": series, "base_town": BASE_TOWN, "towns": sorted(hdb["town"].unique()),
       "latest_sale_year": int(hdb["year"].max())}
Path("hdb_drivers.js").write_text("window.HDB_DRIVERS = " + json.dumps(out, separators=(",", ":")) + ";\n")
print("saved hdb_drivers.js and hdb_data/macro_annual.csv")
