"""
Population as a driver of HDB resale prices: builds a population table with many columns, then
back-tests each column the same way as hdb_drivers_model.py.

1. Downloads five SingStat tables from data.gov.sg (once, then cached in hdb_data/):
     M810001  Indicators On Population, Annual          total, residents, citizens, PRs, non-residents
     M810381  Singapore Residents By Age Group And
              Type Of Dwelling, Annual                  residents living in HDB flats
     M810011  Singapore Residents By Age Group,
              Ethnic Group And Sex, At End June         residents aged 25-34 (the main first-time buyers)
     M830101  Key Indicators On Marriages, Annual        total marriages, resident marriages
     M830201  Key Indicators On Divorces, Annual         divorces and annulments
   and saves hdb_data/population_annual.csv: one row per year, a level, a yearly change and a growth % for each.

2. Back-test, exactly as the driver table in the README:
     price = beta + area + age + storey + town + income (last year) + ONE population column (last year)
   trained on 2001-2019 sales, tested on the same 2020-2026 sales. Also with BTO supply (lag 4) added,
   because Income + BTO lag 4 is the best driver model so far.
   Population is counted at end June; a sale in year Y uses year Y-1, like every other driver (no peeking).

Needs hdb_data/hdb_resale_all.csv (hdb_resale_1990_2026.py) and hdb_data/macro_annual.csv (hdb_drivers_model.py).
Changes nothing else. Prints the table and the back-test.
    conda activate dsai-m3
    python hdb_population_test.py
"""
import gc
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from sklearn.linear_model import LinearRegression

OUT = Path("hdb_data")
API = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/{}"
TEST_FROM, TRAIN_FROM, BASE_TOWN = 2020, 2001, "ANG MO KIO"
SOURCES = {   # name: (data.gov.sg dataset id, cached file, SingStat table)
    "pop":   ("d_3d227e5d9fdec73f3bcadce671c333a6", "pop_indicators_annual.csv", "M810001"),
    "dwell": ("d_986539e65706d7d1c3ee4fc47c403db3", "pop_residents_by_dwelling_annual.csv", "M810381"),
    "age":   ("d_3cf667d761b4bdc6d4d3d3aeec37dea5", "pop_residents_by_age_annual.csv", "M810011"),
    "marr":  ("d_2b2630e253fc45523fd4ce58baa7b668", "pop_marriages_annual.csv", "M830101"),
    "div":   ("d_b9ed468278b4d0023e66e06c1c52253b", "pop_divorces_annual.csv", "M830201"),
}


# ------------------------------------------------------------------ 1. download (once, then cached)
def call(ds, action):
    for _ in range(6):
        r = requests.get(API.format(ds, action), timeout=60)
        if r.status_code == 429:                       # rate limit: wait and try again
            time.sleep(30)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"{action} kept hitting the rate limit for {ds}")


def get(name):
    ds, file, table = SOURCES[name]
    path = OUT / file
    if not path.exists():
        print(f"downloading {name} (SingStat {table}, data.gov.sg {ds}) ...")
        call(ds, "initiate-download")
        for _ in range(12):
            time.sleep(15)
            data = call(ds, "poll-download").get("data", {})
            if data.get("url"):
                pd.read_csv(data["url"]).to_csv(path, index=False)
                break
        else:
            raise RuntimeError(f"no download link for {name}")
        time.sleep(15)                                 # stay under the free rate limit
    return pd.read_csv(path)


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def year_row(df, starts, name):
    """The FIRST row whose label starts with `starts` -> a Series indexed by year."""
    lab = df.columns[0]
    hit = df[df[lab].astype(str).str.strip().str.lower().str.startswith(starts.lower())]
    if hit.empty:
        raise SystemExit(f"{name}: row starting '{starts}' not found; rows are:\n" + "\n".join(df[lab].astype(str).head(60)))
    s = hit.iloc[0].drop(lab)
    s = pd.Series(num(s).values, index=s.index.astype(str))
    s = s[s.index.str[:4].str.isdigit()]
    s.index = s.index.str[:4].astype(int)
    return s.groupby(level=0).mean().dropna().sort_index().rename(name)


def persons(s):
    """SingStat gives some tables in thousands: turn every count into persons."""
    return s * 1000 if s.dropna().median() < 100_000 else s


# ------------------------------------------------------------------ 2. the population table
pop, dwell, age, marr, div = (get(n) for n in SOURCES)
cols = {
    "total_pop":     persons(year_row(pop, "Total Population", "total_pop")),
    "resident_pop":  persons(year_row(pop, "Resident Population", "resident_pop")),
    "citizen_pop":   persons(year_row(pop, "Singapore Citizen Population", "citizen_pop")),
    "pr_pop":        persons(year_row(pop, "Permanent Resident Population", "pr_pop")),
    "nonres_pop":    persons(year_row(pop, "Non-Resident Population", "nonres_pop")),
    "residents_hdb": persons(year_row(dwell, "Total HDB Dwellings", "residents_hdb")),
}
a25 = persons(year_row(age, "25 - 29 Years", "a25"))      # first match = all residents (before the ethnic/sex blocks)
a30 = persons(year_row(age, "30 - 34 Years", "a30"))
cols["residents_25_34"] = (a25 + a30).rename("residents_25_34")
cols["marriages"] = year_row(marr, "Total Marriages", "marriages")
cols["resident_marriages"] = year_row(marr, "Resident Marriages", "resident_marriages")
cols["divorces"] = year_row(div, "Total Divorces And Annulments", "divorces")

P = pd.concat(cols.values(), axis=1)
P = P[(P.index >= 1995) & (P.index <= 2026)]
LEVELS = list(cols)
for c in LEVELS:
    P[c + "_chg"] = P[c].diff()                                  # change from the year before (persons)
    P[c + "_gr"] = (P[c].pct_change(fill_method=None) * 100)     # growth, % a year
P["pr_share"] = P["pr_pop"] / P["resident_pop"] * 100            # PRs as % of residents
P["hdb_share"] = P["residents_hdb"] / P["resident_pop"] * 100    # % of residents living in HDB
P = P.round(3)
P.index.name = "year"
P.to_csv(OUT / "population_annual.csv")

show = ["total_pop", "total_pop_gr", "resident_pop_gr", "citizen_pop_gr", "pr_pop", "pr_pop_gr", "nonres_pop_gr",
        "residents_hdb", "residents_hdb_chg", "residents_25_34", "marriages", "divorces"]
print("\nPopulation table (end June; growth in % a year; counts in persons). Saved to hdb_data/population_annual.csv")
print(P[show].to_string(float_format=lambda v: f"{v:,.1f}"))

# ------------------------------------------------------------------ 3. sales + last year's income, BTO and population
macro = pd.read_csv(OUT / "macro_annual.csv", index_col="year")
hdb = pd.read_csv(OUT / "hdb_resale_all.csv", usecols=["year", "town", "storey_range", "floor_area_sqm", "flat_age", "resale_price"])
ends = hdb["storey_range"].str.split(" TO ", expand=True).astype(int)
hdb["storey"] = (ends[0] + ends[1]) / 2
hdb["price_k"] = hdb["resale_price"] / 1000
prev = hdb["year"] - 1                                                    # year Y sale <- year Y-1 values
hdb["income_k"] = prev.map(macro["income"]) / 1000
hdb["bto4_k"] = (hdb["year"] - 4).map(macro["bto"]) / 1000              # BTO launched 4 years before (as in the README)

# candidate population drivers: (label, column in P, divide by, unit of the coefficient)
CAND = [
    ("Total population growth",            "total_pop_gr",            1,     "per 1 % point"),
    ("Resident population growth",         "resident_pop_gr",         1,     "per 1 % point"),
    ("Citizen population growth",          "citizen_pop_gr",          1,     "per 1 % point"),
    ("PR population growth",               "pr_pop_gr",               1,     "per 1 % point"),
    ("Non-resident population growth",     "nonres_pop_gr",           1,     "per 1 % point"),
    ("Total population (level)",           "total_pop",               1e5,   "per 100,000 people"),
    ("PR population (level)",              "pr_pop",                  1e4,   "per 10,000 PRs"),
    ("Change in residents living in HDB",  "residents_hdb_chg",       1e4,   "per 10,000 more"),
    ("Residents aged 25-34 (level)",       "residents_25_34",         1e4,   "per 10,000 people"),
    ("Change in residents aged 25-34",     "residents_25_34_chg",     1e4,   "per 10,000 more"),
    ("Marriages",                          "marriages",               1e3,   "per 1,000 marriages"),
    ("Resident marriages",                 "resident_marriages",      1e3,   "per 1,000 marriages"),
    ("Divorces and annulments",            "divorces",                1e3,   "per 1,000 divorces"),
]
for _, c, scale, _ in CAND:
    hdb["p_" + c] = prev.map(P[c]) / scale

df = hdb[hdb["year"] >= TRAIN_FROM].dropna(subset=["income_k"]).reset_index(drop=True)
del hdb
gc.collect()
TOWNS = pd.get_dummies(df["town"], dtype="float32").drop(columns=BASE_TOWN)
BASE = ["floor_area_sqm", "flat_age", "storey"]
tr, te = (df["year"] < TEST_FROM).values, (df["year"] >= TEST_FROM).values
y = df["price_k"].values


def backtest(extra):
    """Fit on 2001-2019, score on 2020+; same rows for every model (rows missing a value are dropped and counted)."""
    ok = df[["income_k"] + extra].notna().all(axis=1).values
    X = pd.concat([df[BASE + ["income_k"] + extra], TOWNS], axis=1).values.astype("float32")
    m = LinearRegression().fit(X[ok & tr], y[ok & tr])
    err = m.predict(X[ok & te]) - y[ok & te]
    yrs = df.loc[ok & te, "year"].values
    by_year = pd.Series(np.abs(err)).groupby(yrs).mean()
    out = {"mae": np.abs(err).mean(), "rmse": np.sqrt((err ** 2).mean()), "bias": err.mean(),
           "coef": list(m.coef_[len(BASE) + 1: len(BASE) + 1 + len(extra)]), "by_year": by_year,
           "train_from": int(df.loc[ok & tr, "year"].min()), "n_test": int((ok & te).sum())}
    del X, m
    gc.collect()
    return out


def line(label, r, unit=""):
    co = "  ".join(f"{v:+.2f}k" for v in r["coef"])
    print(f"  {label:44} {r['train_from']:>5} | {r['mae']:6.1f} {r['rmse']:6.1f} {r['bias']:+7.1f} | {co} {unit}")


for with_bto in (False, True):
    base_cols = ["bto4_k"] if with_bto else []
    title = "Income + BTO supply (lag 4)" if with_bto else "Income"
    print(f"\nBack-test: {title} + one population column; trained 2001-2019 (BTO lag 4: from 2005), tested on 2020+ sales ($k)")
    print(f"  {'model':44} {'from':>5} | {'MAE':>6} {'RMSE':>6} {'bias':>7} | " + ("coefficients: BTO lag 4 (per 1,000 units), then population" if with_bto else "population coefficient"))
    ref = backtest(base_cols)
    line(title + " (reference)", ref)
    res = {}
    for label, c, _, unit in CAND:
        res[label] = backtest(base_cols + ["p_" + c])
        line("+ " + label, res[label], unit)
    print(f"  MAE by test year (reference {title}, then each population column):")
    yrs = list(ref["by_year"].index)
    print(f"  {'':44} " + " ".join(f"{yy:>6}" for yy in yrs))
    print(f"  {'reference':44} " + " ".join(f"{ref['by_year'].get(yy, np.nan):6.1f}" for yy in yrs))
    for label, r in res.items():
        print(f"  {label:44} " + " ".join(f"{r['by_year'].get(yy, np.nan):6.1f}" for yy in yrs))

print("\nRead it like the driver table: a population column helps only if its MAE is below the reference row,")
print("its bias stays near 0, and its coefficient has a sensible sign (more people -> higher prices).")
print("Note the 2021 row of the table above: total population fell while resale prices rose.")
