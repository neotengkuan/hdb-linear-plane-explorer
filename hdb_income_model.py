"""
HDB resale price model with ONE outside table: Singapore median household income.

    price = beta + w_area x floor area + w_age x flat age + w_storey x storey
                 + town effect + w_income x median household income (last year)

Then the page hdb-future-price.html uses the coefficients to price a hypothetical flat
in a future year, for an income growth rate the user chooses.

Income table: SingStat "Key Indicators On Household Employment Income Among Resident
Employed Households, Annual" on data.gov.sg (dataset d_6d878eb9c5a47f54fee7ce496f681e8d),
row "Median Monthly Household Employment Income Including Employer CPF Contributions".

Needs hdb_data/hdb_resale_all.csv from hdb_resale_1990_2026.py.
    conda activate dsai-m3
    python hdb_income_model.py
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score

OUT_DIR = Path("hdb_data")
INCOME_ID = "d_6d878eb9c5a47f54fee7ce496f681e8d"
INCOME_ROW = "Median Monthly Household Employment Income Including Employer CPF Contributions"
INCOME_CSV = OUT_DIR / "income_key_indicators.csv"
API = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/{}"
BASE_TOWN = "ANG MO KIO"            # town dummies are measured against this town
TEST_FROM = 2020                    # back-test: train before 2020, test 2020 onwards


# ------------------------------------------------------------------ 1. income table
def call(action):
    for _ in range(6):
        r = requests.get(API.format(INCOME_ID, action), timeout=60)
        if r.status_code == 429:                       # too many requests: wait and retry
            time.sleep(30)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"{action} kept hitting the rate limit")


if not INCOME_CSV.exists():
    print("downloading the income table from data.gov.sg ...")
    call("initiate-download")
    for attempt in range(12):
        time.sleep(15)
        data = call("poll-download").get("data", {})
        print(f"  poll {attempt + 1}: {data.get('status')}")
        if data.get("url"):
            pd.read_csv(data["url"]).to_csv(INCOME_CSV, index=False)
            break
    else:
        raise RuntimeError("no download link for the income table")

raw = pd.read_csv(INCOME_CSV)
label_col = raw.columns[0]                                           # "DataSeries"
row = raw[raw[label_col].astype(str).str.strip() == INCOME_ROW]
if row.empty:
    raise SystemExit(f"row not found: {INCOME_ROW}\nrows are:\n" + "\n".join(raw[label_col].astype(str)))
income = (row.drop(columns=label_col).T.iloc[:, 0]                   # wide (one column per year) -> long
          .rename("income").reset_index().rename(columns={"index": "year"}))
income["year"] = income["year"].astype(str).str.extract(r"(\d{4})")[0].astype(int)
income["income"] = pd.to_numeric(income["income"].astype(str).str.replace(",", ""), errors="coerce")
income = income.dropna().sort_values("year").reset_index(drop=True)
print("\nMedian monthly household income (incl. employer CPF), $:")
print(income.to_string(index=False))

# ------------------------------------------------------------------ 2. join to every sale
# A sale in year Y gets the income of year Y-1: that number was published before the sale,
# so the model never uses information from the future. It also gives 2026 sales a value.
hdb = pd.read_csv(OUT_DIR / "hdb_resale_all.csv",
                  usecols=["month", "year", "town", "storey_range", "floor_area_sqm", "flat_age", "resale_price"])
ends = hdb["storey_range"].str.split(" TO ", expand=True).astype(int)
hdb["storey"] = (ends[0] + ends[1]) / 2
hdb["price_k"] = hdb["resale_price"] / 1000
lag = income.assign(year=income["year"] + 1).rename(columns={"income": "income_last_year"})
df = hdb.merge(lag, on="year", how="inner")                          # keeps sales with a known last-year income
df["income_k"] = df["income_last_year"] / 1000                       # in $k per month
print(f"\nsales used: {len(df):,} ({df['month'].min()[:7]} to {df['month'].max()[:7]})")

towns = sorted(df["town"].unique())
dummies = pd.get_dummies(df["town"], dtype=float).drop(columns=BASE_TOWN)
NUM = ["floor_area_sqm", "flat_age", "storey", "income_k"]
X = pd.concat([df[NUM], dummies], axis=1)
y = df["price_k"]

# ------------------------------------------------------------------ 3. back-test on years it has not seen
train, test = df["year"] < TEST_FROM, df["year"] >= TEST_FROM
bt = LinearRegression().fit(X[train], y[train])
pred = bt.predict(X[test])
mae = mean_absolute_error(y[test], pred)
print(f"\nBack-test: trained on {df.loc[train, 'year'].min()}-{TEST_FROM - 1}, tested on {TEST_FROM}-{df['year'].max()}")
print(f"  MAE = ${mae:.1f}k   R2 = {r2_score(y[test], pred):.3f}   mean error = {np.mean(pred - y[test]):+.1f}k (+ means too high)")
bt_years = (pd.DataFrame({"year": df.loc[test, "year"], "actual": y[test], "pred": pred})
            .groupby("year").mean().round(1).reset_index())
print(bt_years.to_string(index=False))

# ------------------------------------------------------------------ 4. final model on all years
m = LinearRegression().fit(X, y)
coef = dict(zip(X.columns, m.coef_))
r2 = m.score(X, y)
print(f"\nFinal model on all {len(df):,} sales, R2 = {r2:.3f}")
print(f"  beta (intercept)        {m.intercept_:9.3f} $k")
for c in NUM:
    print(f"  {c:22} {coef[c]:9.3f} $k per unit")
print(f"  town effects vs {BASE_TOWN.title()}: " + ", ".join(f"{t.title()} {coef[t]:+.1f}" for t in towns if t != BASE_TOWN))

yearly = (df.assign(fit=m.predict(X)).groupby("year")[["price_k", "fit"]].mean().round(1).reset_index()
          .rename(columns={"price_k": "actual"}))
last = income.iloc[-1]
cagr = {f"{n}y": round(((last["income"] / income.loc[income["year"] == last["year"] - n, "income"].iloc[0]) ** (1 / n) - 1) * 100, 2)
        for n in (5, 10, 20) if (income["year"] == last["year"] - n).any()}
print(f"\nIncome growth per year up to {int(last['year'])}: " + ", ".join(f"last {k}: {v}%" for k, v in cagr.items()))

out = {"beta": round(m.intercept_, 3), "coef": {k: round(v, 4) for k, v in coef.items()},
       "base_town": BASE_TOWN, "towns": towns, "r2": round(r2, 3), "n": len(df),
       "period": f"{df['month'].min()[:7]} to {df['month'].max()[:7]}",
       "latest_sale_year": int(df["year"].max()),
       "income": income.astype({"year": int}).values.tolist(), "income_cagr": cagr,
       "backtest": {"train": f"{df.loc[train, 'year'].min()}-{TEST_FROM - 1}", "test": f"{TEST_FROM}-{df['year'].max()}",
                    "mae": round(mae, 1), "r2": round(r2_score(y[test], pred), 3), "years": bt_years.values.tolist()},
       "yearly": yearly.values.tolist()}
Path("hdb_income.js").write_text("window.HDB_INCOME = " + json.dumps(out, separators=(",", ":")) + ";\n")
print("saved hdb_income.js")
