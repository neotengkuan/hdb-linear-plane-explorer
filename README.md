# HDB Linear Plane Explorer

Interactive pages that explain linear regression — what the intercept (β) and the coefficients (ω) mean — using real HDB resale prices from data.gov.sg: **987,450 sales, Jan 1990 – Oct 2026**. The last page uses the same method to price a hypothetical flat up to 10 years ahead, with outside economic drivers, government policy rounds and global events.

## Open the pages
| Page | What it shows |
|---|---|
| **[Linear Plane Explorer](https://neotengkuan.github.io/hdb-linear-plane-explorer/linear-plane-explorer.html)** | A two-input plane `y = β + ω₁x₁ + ω₂x₂` in 3D. Maths mode with sliders; HDB mode with the plane fitted for every year 1990–2026; and the full model (floor area, flat age, storey, town) with a town comparison |
| **[HDB 3D Planes](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-3d-planes.html)** | Five pairs of inputs, each its own fitted plane, with real sales as dots and a separate plane for every town |
| **[HDB Future Price](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-future-price.html)** | Price a hypothetical flat in a future year. Pick a driver, a policy change and a global event; see the back-test error for each driver |

## 1. Linear Plane Explorer
- **Plane for 2023 – Oct 2026** (99,729 sales): `price = $236.4k + $5.27k × floor area (m²) − $4.42k × flat age (years)`, R² = 0.533.
- **One plane for all years 1990–2026**: the age coefficient turns *positive* (+$4.40k), R² = 0.325. Older flats were mostly sold in later, pricier years, so age picks up the price rise over time — an example of omitted-variable bias.
- **Full model** (floor area, flat age, storey, town; 2023 – Oct 2026): R² = 0.823. Floor area +$6.12k per m², age −$6.03k per year, storey +$5.97k per floor. Town effects are measured against Ang Mo Kio (e.g. Bukit Timah +$221k, Choa Chu Kang −$218k). Adding town makes the age penalty larger, because older flats sit more often in pricier mature towns.

## 2. HDB 3D Planes
Fitted with scikit-learn `LinearRegression`; prices in $k.

| Inputs | Sales used | β | ω₁ | ω₂ | R² |
|---|---|---|---|---|---|
| Floor area × flat age | 2023–2026 | 236.39 | +5.271 per m² | −4.425 per year | 0.533 |
| Floor area × storey | 2023–2026 | −7.19 | +5.451 per m² | +12.532 per floor | 0.560 |
| Flat age × storey | 2023–2026 | 637.46 | −3.761 per year | +9.510 per floor | 0.209 |
| Floor area × sale year | 1990–2026 | (shown from 1990) | +3.532 per m² | +12.907 per year | 0.732 |
| Flat age × sale year | 1990–2026 | (shown from 1990) | −4.952 per year of age | +15.849 per year | 0.574 |

With sale year in the model, flat age is negative again: the positive age slope in the all-years plane was the price rise over time, not age.

## 3. HDB Future Price
### The model
`price = β + area + age + storey + town + driver (previous year's value)` — fitted on sales from 2001 (income data starts in 2000; each sale uses the previous year's figure, so the model only uses information published before the sale). Policy-round and event windows are added as 0/1 training columns.

### Drivers and back-test
Every model is trained on 2001–2019 only (interest rate: 2006–2019, as SORA starts in 2005) and tested on the **same 2020–2026 sales it never saw**.

| Driver | Test MAE | Test RMSE | Test MAPE | Test R² | Too high / low | MAE with policy/event columns |
|---|---|---|---|---|---|---|
| Median household income | $77.5k | $110.5k | 13.4% | 0.677 | −$23.4k | $75.9k |
| **Private property price index (URA)** | **$76.0k** | $104.9k | 13.7% | 0.709 | −$4.1k | **$73.5k** |
| Real GDP per person | $83.3k | $117.7k | 14.1% | 0.633 | −$32.7k | $82.7k |
| Income + interest rate (SORA) | $155.0k | $199.6k | 24.8% | −0.054 | −$147.4k | $120.2k |

- **MAE** = average miss per sale; **RMSE** weights big misses more; **MAPE** = average miss as % of price.
- Errors grow the further ahead the model predicts (Income: $62k in 2021 → $96k in 2026).
- **Income + interest rate failed**: trained when rates were near zero, it learned "higher rate → lower price"; when SORA rose to 3.4–3.7% in 2023–24, prices kept rising, and it predicted about $147k too low.

### Government policy and global events
Each policy round or event is measured on **actual resale prices** (flat mix removed with a flat-only model on all sales from 1990 — no driver), 1, 2 and 3 years later, against a baseline:
- **Policy rounds** — against the trend in the 12 months before (a round is aimed at that trend).
- **Global events** — against **normal growth**, the long-run average of **4.9% a year** (1990–2026).

| Group | Rounds | vs baseline after 1 yr | 2 yrs | 3 yrs |
|---|---|---|---|---|
| Loan limits (LTV, MSR, TDSR, tenure) | 5 | −4.3% | −9.5% | −12.7% |
| SSD | 4 | −1.6% | −3.3% | −10.0% |
| ABSD | 5 | −2.6% | −7.0% | −10.2% |
| Easing | 2 | +0.1% | +5.6% | +13.5% |
| Crisis followed by QE (2008 GFC, 2020 COVID) | 2 | +0.6% | +6.8% | +12.3% |
| Crisis without QE (2001 recession, 2003 SARS) | 2 | −4.0% | −7.8% | −14.6% |
| Interest-rate shock (2022) | 1 | +3.5% | +3.6% | +6.3% |

On the page, choosing a policy or event "in year T" multiplies prices in T+1, T+2 and T+3 onwards by these amounts.

### Why QE matters: crises with and without quantitative easing
**What QE is.** Quantitative easing is when a central bank creates new money and uses it to buy government bonds and other assets in large amounts — used when interest rates are already near zero and cannot be cut further. It works in three steps:
1. **Long-term interest rates fall**, including mortgage rates.
2. **More money looks for returns**: investors pushed out of low-yielding bonds move into stocks, property and other markets, including Singapore.
3. **Asset prices rise first**, before wages or consumer prices.

**How US QE reaches HDB prices.** Singapore's central bank (MAS) manages the exchange rate, not interest rates, so Singapore interest rates follow US rates. When the US Federal Reserve holds rates at zero and runs QE, Singapore mortgage rates fall too. In this data, SORA averaged **2.3–3.3%** in 2005–2007, then **0.05–0.27%** in 2009–2013 and **0.20–0.45%** in 2020–2021.

| | Sep 2008 — Global Financial Crisis | Apr 2020 — COVID-19 | Sep 2001 — 9/11 and recession | Mar 2003 — SARS |
|---|---|---|---|---|
| Central bank response | Fed cut to near zero and started QE (from Nov 2008), more rounds in 2010 and 2012 | Fed cut to zero and started bond buying (Mar 2020), running until Mar 2022 | Rate cuts only, no QE | No QE (local health shock) |
| Singapore rates afterwards | SORA about 0.1% in 2010–2013 | SORA about 0.2% in 2021 | — | — |
| HDB prices 3 years later | **+31.4%** | **+27.5%** | **−0.7%** | **−2.3%** |
| vs normal growth (+15.3% over 3 years) | **+14.0%** | **+10.6%** | **−13.9%** | **−15.3%** |
| Pattern | Small dip, then a steep climb 2009–2012 | Flat during lockdown, then a steep climb 2021–2023 | Flat to falling | Flat to falling |
| Government response | Cooling rounds Sep 2009 – Aug 2013 (loan limits, SSD, ABSD, TDSR) | Cooling rounds Dec 2021, Sep 2022, Apr 2023 | — | — |

**With QE**, prices dipped or stalled at first, then rose well above normal once cheap money arrived — and both times the government had to cool the market repeatedly, which fits QE-driven demand. **Without QE**, a recession or health scare simply reduced demand (job worries, fewer buyers), and nothing pushed prices back up within three years.

**What this does not prove.** Two other things differed between the pairs:
- **HDB supply** — in the early 2000s HDB had surplus flats (it moved to Build-To-Order in 2001), which held resale prices down in 2001–2003; in 2020–2022, COVID halted BTO construction and delayed keys, pushing buyers to resale.
- **Population** — 2008–2012 also had fast population growth, adding demand.

With only two examples per group, the fair summary is: *after crises followed by QE, HDB prices rose about 12% above normal within 3 years; after crises without QE, they fell about 15% below normal; housing supply moved the same way each time, so both likely contributed.*

### Limitations
- One driver at a time; every slope is a straight line; town effects are fixed.
- Each crisis group has only two examples; the 2020 case also includes BTO construction delays.
- Policy rounds close together (e.g. Jan, Jun, Aug 2013) share the credit.
- Measured effects are associations from past data, not proof of cause. Use the back-test MAE (about ±$75k) as the uncertainty around any future price.

## Data (all from data.gov.sg)
- HDB resale flat prices — 5 datasets, Jan 1990 – Oct 2026
- Median monthly household employment income incl. employer CPF (SingStat) — 2000–2025
- URA private residential property price index, All Residential — quarterly, 1975–2026
- Per capita GDP in chained 2015 dollars (SingStat) — 1960–2025
- Singapore Overnight Rate Average, SORA (MAS) — monthly, 2005–2026
- Policy rounds and events: `hdb_events.csv` (dates and sources listed per row; edit it to add or correct rows)

## Files
| File | What it does |
|---|---|
| `hdb_resale_1990_2026.py` | Downloads the 5 resale datasets, combines them, fits the plane for each year |
| `hdb_pairs.py` | Fits the 5 input-pair planes → `hdb_pairs.js` |
| `hdb_drivers_model.py` | Downloads the 4 driver tables, fits and back-tests each driver model, measures policy/event effects → `hdb_drivers.js` and `hdb_data/macro_annual.csv` |
| `hdb_events.csv` | Policy rounds and global events: month, group, description, source |
| `*.html` | The three pages; `index.html` opens the explorer |

## Rebuild
```
conda activate dsai-m3
python hdb_resale_1990_2026.py   # about 5-10 minutes (data.gov.sg rate limit)
python hdb_pairs.py
python hdb_drivers_model.py
```
Downloaded data stays in `hdb_data/`, which is kept out of the repo by `.gitignore`.
