# HDB Linear Plane Explorer

Interactive pages that explain linear regression — what the intercept (β) and the coefficients (ω) mean — using real HDB resale prices from data.gov.sg: **987,450 sales, Jan 1990 – Oct 2026**. The last page uses the same method to price a hypothetical flat up to 10 years ahead, with outside economic drivers, government policy rounds and global events.

## Open the pages
| Page | What it shows |
|---|---|
| **[Linear Plane Explorer](https://neotengkuan.github.io/hdb-linear-plane-explorer/linear-plane-explorer.html)** | A two-input plane `y = β + ω₁x₁ + ω₂x₂` in 3D. Maths mode with sliders; HDB mode with the plane fitted for every year 1990–2026; and the full model (floor area, flat age, storey, town) with a town comparison |
| **[HDB 3D Planes](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-3d-planes.html)** | Five pairs of inputs, each its own fitted plane, with real sales as dots and a separate plane for every town |
| **[HDB Future Price](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-future-price.html)** | Price a hypothetical flat — or a real block — in a future year. Opens on the most accurate model (income + BTO supply + your block's location, MRT and lease decay; back-test miss about $64k / 11%). Or pick one of 13 single drivers (income, private PPI, GDP, interest rate, BTO supply, new flats available, flats completed, private pipeline); add a policy change and a global event; see the back-test error for each |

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
`price = β + area + age + storey + town + driver (previous year's value)` — fitted on sales from 2001 (income data starts in 2000; each sale uses the previous year's figure, so the model only uses information published before the sale). Policy rounds and global events are **not** regression columns: tried as 49 one-year 0/1 windows, they made the back-test worse (overfitting), so they are measured separately with an event study (below).

### Drivers and back-test
Every model is trained on 2001–2019 only (interest rate and BTO lag 5: 2006–2019; BTO lag 4: 2005–2019) and tested on the **same 2020–2026 sales it never saw**.

| Driver | Test MAE | Test RMSE | Test MAPE | Test R² | Too high / low | For comparison: MAE with 49 policy/event 0/1 columns |
|---|---|---|---|---|---|---|
| Median household income | $77.5k | $110.5k | 13.4% | 0.677 | −$23.4k | $79.7k |
| **Private property price index (URA)** | **$76.0k** | $104.9k | 13.7% | 0.709 | −$4.1k | $79.9k |
| Real GDP per person | $83.3k | $117.7k | 14.1% | 0.633 | −$32.7k | $93.7k |
| Income + interest rate (SORA) | $155.0k | $199.6k | 24.8% | −0.054 | −$147.4k | $113.3k |
| **Income + BTO supply (lag 4)** | **$74.7k** | **$102.0k** | 13.9% | **0.725** | **+$0.4k** | $91.4k |
| Income + BTO supply (lag 5) | $106.2k | $128.1k | 22.0% | 0.566 | +$73.2k | $72.1k |
| Income + private pipeline (lag 4) | $77.4k | $108.6k | 13.9% | 0.688 | −$13.3k | $82.8k |
| Income + private pipeline (lag 5) | $79.1k | $105.7k | 15.1% | 0.704 | +$7.8k | $79.3k |

- **MAE** = average miss per sale; **RMSE** weights big misses more; **MAPE** = average miss as % of price.
- Errors grow the further ahead the model predicts (Income: $62k in 2021 → $96k in 2026).
- **Income + BTO supply (lag 4) is the best driver**: lowest test MAE and RMSE, and almost no bias (+$0.4k). Each extra 1,000 BTO units launched four years earlier — roughly when they complete — goes with **−$4.19k** on resale prices. It did best in 2021–2024, the years of the post-COVID BTO delays ($61–76k a year vs $63–82k for the private PPI).
- **BTO lag 5 and the private pipeline did not help**: lag 5 was about $73k too high on average; the private pipeline (lag 4 or 5) scored about the same as income alone.
- BTO launches start in 2001, and before about 2005 most new flats came through RFS/WIS, which the series does not count — so the BTO models train from 2005/2006.
- **Tested: three ways to measure new HDB supply.** BTO launches only exist from 2001, so with a 4-year lag the BTO models start in 2005, even though plenty of new flats were supplied in 2000–2004. Two longer series were therefore tested as separate drivers, all scored on the same 2020–2026 sales:

  | Supply measure | Trains from | Driver MAE | Location model MAE |
  |---|---|---|---|
  | **BTO units launched, lag 4 (used)** | 2005 | **$74.7k** | **$64.2k** |
  | HDB flats completed (official, 2000–2024), lag 1 | 2001 | $75.9k* | $68.0k* |
  | New flats available: RFS 1995–2000 (newspaper-RAG bridge, `HDB_RAG_Reconciled_Lag4_Lag5_2000_2024.xlsx`) + BTO 2001+, lag 4 | 2001 | $78.3k | $67.3k ($66.9k with a 0/1 column for the RFS years) |
  | HDB flats completed, lag 4 | 2004 | $80.6k | $74.2k |
  | New flats available, lag 5 | 2001 | $86.1k | – |
  | HDB flats completed, lag 5 | 2005 | $94.4k | $89.5k |

  \*tested on 2020–2025 only (2025 completions not yet published).

  BTO launches at lag 4 stay the best predictor. A launch four years before the sale is roughly when those flats **complete and owners collect keys**: real extra supply, decided in an earlier market, so not a reaction to today's prices (coefficient −$3.5k per extra 1,000 units). Completions at lag 1 come closest, showing 2001–2004 do carry information; completions lagged 4–5 years point at the wrong period and are badly biased (−$53k / −$76k). Mixing the RFS availability *stock* with BTO launch *flows* costs about $3k; it also misses the 2001–03 glut of ready unsold flats (about 17,500 in early 2002), which a lagged figure cannot capture. All five alternatives appear in the page's driver dropdown.

- **Tested and rejected: the announcement effect (lag 0 and lag 1).** Buyers who book a BTO leave the resale market at launch, not at key collection, so launches in the sale year or the year before were tested too:

  | Supply measure | Trains from | Driver MAE | Location model MAE | Effect per extra 1,000 units |
  |---|---|---|---|---|
  | BTO launched, same year (lag 0) | 2001 | $85.8k* | $82.3k* | **+$7.1k** |
  | New flats available, RFS 2000 + BTO, lag 1 | 2001 | $90.6k | $87.9k | **+$6.3k** |
  | BTO launched, year before (lag 1) | 2002 | $98.1k | $95.6k | **+$7.0k** |
  | *BTO launched, lag 4 (used), for comparison* | 2005 | $74.7k | $64.2k | −$3.5k |

  \*tested on 2020–2025 only (2026 launches not yet published).

  The sign is the wrong way round: more launches go with **higher** prices. This is **reverse causality**: HDB launches more *because* prices are hot (launches rose from 1,243 in 2005 to over 25,000 a year in 2011–13 after the 2007–10 surge, and to over 23,000 in 2022–23 after the COVID surge). In the same year the two effects cannot be separated, and the government's response dominates. The announcement effect is probably real, but yearly launch totals cannot measure it. Four years later the launch decision is old news and only the supply effect is left, which is why lag 4 works. These three run in `hdb_drivers_model.py` and `hdb_location_model.py` (models L, M, N) and are printed in the back-test, but are kept off the page, where a slider showing "more BTO, higher price" would mislead.
- **Income + interest rate failed**: trained when rates were near zero, it learned "higher rate → lower price"; when SORA rose to 3.4–3.7% in 2023–24, prices kept rising, and it predicted about $147k too low.

### Government policy and global events
**Sources:** `policy_events.csv` (30 policy rounds, 1996–2026, mostly MAS-cited) and `global_events.csv` (19 global and local shocks, 1997–2025) — the dbt seeds behind the `int_policy_month` model.

Each round or event is measured on **actual resale prices** (flat mix removed with a flat-only model on all sales from 1990 — no driver), 1, 2 and 3 years later, against a baseline:
- **Policy rounds** — the trend in the 12 months before for year 1 (a round is aimed at that trend), then normal growth for years 2 and 3 (no boom or slump runs at full speed for three years).
- **Global events** — **normal growth**, the long-run average of **4.9% a year** (1990–2026).

| Group | Rounds | vs baseline after 1 yr | 2 yrs | 3 yrs |
|---|---|---|---|---|
| Loan limits & HDB rules (LTV, MSR, TDSR, tenure, stress rate, wait-out, MOP) | 9 | −4.3% | −10.0% | −11.9% |
| SSD | 5 | −3.4% | −5.8% | −10.8% |
| ABSD | 6 | −2.2% | −5.1% | −7.2% |
| BSD / tax | 2 | −1.4% | −1.0% | −3.4% |
| Easing (incl. grants) | 8 | −0.7% | −1.0% | −1.7% |
| **Crisis followed by QE** (2008 GFC, 2020 COVID) | 2 | −0.8% | +6.8% | **+12.0%** |
| **Crisis without QE** (1997 Asian crisis, 2000 dot-com, 2001 9/11, 2003 SARS) | 4 | −10.6% | −18.0% | **−21.8%** |
| Fed tightening / taper (2013, 2022) | 2 | −4.0% | −9.8% | −11.2% |
| Trade / geopolitical shock (2018, 2022, 2025) | 3 | −2.2% | −1.6% | +2.5% |
| Other financial shock (2007 subprime onset, 2015 China) | 2 | +5.6% | +2.2% | +2.7% |
| Local lockdown (2020 Circuit Breaker) | 1 | +1.8% | +6.2% | +10.6% |
| Fed easing (Sep 2024) | 1 | −0.8% | −6.8% | n/a |

Every tightening group comes out negative. Easing rounds come out close to zero: they were usually made in weak markets, and did not lift HDB prices above the baseline. Four low-relevance events (2010 euro crisis, 2011 US downgrade, 2016 Brexit, 2023 US bank stress) are shown in the table but not averaged.

On the page, choosing a policy or event "in year T" multiplies prices in T+1, T+2 and T+3 onwards by these amounts.

### Why QE matters: crises with and without quantitative easing
**What QE is.** Quantitative easing is when a central bank creates new money and uses it to buy government bonds and other assets in large amounts — used when interest rates are already near zero and cannot be cut further. It works in three steps:
1. **Long-term interest rates fall**, including mortgage rates.
2. **More money looks for returns**: investors pushed out of low-yielding bonds move into stocks, property and other markets, including Singapore.
3. **Asset prices rise first**, before wages or consumer prices.

**How US QE reaches HDB prices.** Singapore's central bank (MAS) manages the exchange rate, not interest rates, so Singapore interest rates follow US rates. When the US Federal Reserve holds rates at zero and runs QE, Singapore mortgage rates fall too. In this data, SORA averaged **2.3–3.3%** in 2005–2007, then **0.05–0.27%** in 2009–2013 and **0.20–0.45%** in 2020–2021.

| | Sep 2008 — Global Financial Crisis | Jan 2020 — COVID-19 | Jul 1997 — Asian Financial Crisis | Mar 2000 — Dot-com bust | Sep 2001 — 9/11 | Mar 2003 — SARS |
|---|---|---|---|---|---|---|
| Central bank response | Fed cut to near zero and started QE (from Nov 2008), more rounds in 2010 and 2012 | Fed cut to zero and started bond buying (Mar 2020), running until Mar 2022 | No QE | Rate cuts only, no QE | Rate cuts only, no QE | No QE (local health shock) |
| Singapore rates afterwards | SORA about 0.1% in 2010–2013 | SORA about 0.2% in 2021 | — | — | — | — |
| HDB prices 3 years later | **+31.4%** | **+26.8%** | **−20.9%** | **−15.3%** | **−0.7%** | **−2.3%** |
| vs normal growth (+15.3% over 3 years) | **+14.0%** | **+10.0%** | **−31.4%** | **−26.5%** | **−13.9%** | **−15.3%** |
| Pattern | Small dip, then a steep climb 2009–2012 | Flat during lockdown, then a steep climb 2021–2023 | Steep fall | Falling | Flat to falling | Flat to falling |
| Government response | Cooling rounds Sep 2009 – Dec 2013 (loan limits, SSD, ABSD, TDSR) | Cooling rounds Dec 2021, May 2022, Sep 2022, Apr 2023 | SSD suspended (Nov 1997) | — | Easing (Oct 2001) | — |

**With QE**, prices dipped or stalled at first, then rose well above normal once cheap money arrived — and both times the government had to cool the market repeatedly, which fits QE-driven demand. **Without QE**, a recession or health scare simply reduced demand (job worries, fewer buyers), and nothing pushed prices back up within three years.

**What this does not prove.** Two other things differed between the pairs:
- **HDB supply** — in the early 2000s HDB had surplus flats (it moved to Build-To-Order in 2001), which held resale prices down in 2001–2003; in 2020–2022, COVID halted BTO construction and delayed keys, pushing buyers to resale.
- **Population** — 2008–2012 also had fast population growth, adding demand.

With two QE examples and four without, the fair summary is: *after crises followed by QE, HDB prices rose about 12% above normal within 3 years; after crises without QE, they fell about 22% below normal; housing supply moved the same way each time, so both likely contributed.*

### Location model: your block, the MRT in the sale year, and lease decay
The page opens on driver **"Income + BTO lag 4 + location (your block)"**, the most accurate model. Type a block and street (e.g. `82B CIRCUIT RD`) and pick the flat type and model: the page fills in that block's own location, sets the town, and recomputes the MRT network for the sale year you choose. The other 13 drivers are still in the dropdown.

#### Back-test: how much each step added
Trained on 2005–2019, tested on 2020–2026 sales it never saw (178,801 test sales; same sales for every row):

| Model | Test MAE | Test RMSE | MAPE | Bias | What the step fixed |
|---|---|---|---|---|---|
| Income alone | $77.5k | $110.5k | 13.4% | −$23.4k | (starting point) |
| A. Income + BTO lag 4 | $74.7k | $102.0k | 13.9% | +$0.4k | price **level** over time |
| B. + flat type & model | $72.4k | $98.6k | 13.5% | +$0.3k | 3-room vs Executive, Model A vs DBSS etc. at the same size |
| C. + CBD, mall, school | $71.1k | $97.1k | 13.3% | +$0.8k | where the block is |
| D. + MRT at the sale date | $70.5k | $96.2k | 13.1% | −$2.2k | MRT open / announced at the time of sale |
| E. D on log price | $94.1k | $117.7k | 17.7% | +$84.8k | worse: a log model compounds income growth into runaway prices |
| **F. D + lease-decay curve** | **$64.2k** | **$90.8k** | **11.3%** | −$12.3k | **old flats** (see below); **used on the page** |

From income alone to F, the typical miss fell by **$13.3k (17%)** and the large misses (RMSE) by $19.7k (18%). Every test year improved:

| Test year | A | D | **F** |
|---|---|---|---|
| 2020 | $90.4k | $81.6k | **$76.2k** |
| 2021 | $60.6k | $54.1k | **$50.1k** |
| 2022 | $61.4k | $59.0k | **$55.4k** |
| 2023 | $64.2k | $61.9k | **$56.4k** |
| 2024 | $76.1k | $73.6k | **$66.1k** |
| 2025 | $82.8k | $80.3k | **$72.2k** |
| 2026 | $94.5k | $89.9k | **$79.1k** |

The largest remaining error is **market timing**: every model misses most in 2020 (the COVID dip broke the trend) and 2025–26 (the run-up), because one income figure cannot follow a boom or a dip. The test bias of −$12.3k means F is slightly too low on average in 2020–26: recent prices of young flats rose faster than the history it learned from.

#### Why R² here is lower than a "valuation" R²
R² depends on how the test is set up, not only on the model:

| Test | R² | MAE | Question it answers |
|---|---|---|---|
| Fit on all years, scored on the same years | 0.853 (model D) | – | How well does the line fit the data it learned from? |
| Random 80/20 split (test sales from the same years as training) | **0.854** (model D) | **$54.9k** | **Valuation**: what is this flat worth in a year the model already knows? |
| Train to 2019, test 2020–26 (the page) | **0.755** (model D) | **$70.5k** | **Forecasting**: what will it be worth in years the model has never seen? |

A random split lets the model see other sales from the same year, so it knows that year's price level and only has to rank flats within it. The time-based back-test must also guess the price level of years it never saw, which is the harder and more honest test for a future-price page. Models with year or month dummies reach R² of about 0.90–0.95 on a random split, but cannot forecast at all: there is no dummy for 2031.

#### Location features
| Feature | From | Effect in model D (same town, same flat) |
|---|---|---|
| Km to the nearest MRT **already open** in the sale month | block coordinates + station opening dates | **−$38k per km** |
| Km **closer** an announced-but-not-open station is | announcement and opening dates | **+$34k per km**: buyers price a new station in before it opens |
| Announced station in the first / second half of its wait | midpoint between announcement and opening | first half −$46k (LTA announces stations for under-served, cheaper estates, so the flag mostly marks those areas); second half near 0 (the gain is already in the price) |
| Km to the CBD | block lookup | −$8.4k per km |
| Km to the nearest mall | block lookup | −$7.5k per km |
| Within 1 km of a high-demand primary school | block lookup | +$5.8k (the distance itself comes out positive because it overlaps with the 1 km flag and the town dummies, so read the two together) |
| Flat type and flat model | resale data | dummies (base: 4 Room, Model A); models with fewer than 2,000 sales grouped as Other |

**No look-ahead.** A station counts only from its announcement date; before that, a sale knows nothing about it. Future years use the planned opening dates, so a 2031 price already includes, for example, the Cross Island Line if the block is near it. On the page, the panel under the block box shows, for the chosen sale year: the nearest open MRT, any closer announced station (with its opening year and which half of the wait it is in), the MRT effect in that year and today, the CBD, mall and school distances with their dollar effects, and the flat type and model effects.

#### Lease decay, measured from past sales
**The problem.** Models A–D gave every year of age the same cost (−$3.1k a year in D). Splitting D's errors by flat age showed the straight line was wrong at both ends:

| Flat age | Sales | Bias, straight line (D) | Bias, curve (F) | MAE D | MAE F |
|---|---|---|---|---|---|
| 0–9 | 109,944 | +$5.8k | +$0.6k | $53.7k | $51.9k |
| 10–19 | 111,450 | +$5.2k | −$0.4k | $54.1k | $52.9k |
| 20–29 | 147,425 | −$7.1k | −$0.8k | $51.9k | $51.5k |
| 30–39 | 112,756 | −$16.3k | +$0.1k | $55.2k | $54.5k |
| 40–49 | 45,710 | **+$23.2k** | +$1.8k | $62.0k | $53.5k |
| 50+ | 6,938 | **+$86.8k** (24% of the price) | +$1.8k | $101.7k | **$52.4k** |

(Fitted on all years; + = model too high.) The straight line undervalued flats aged 20–39 and badly overvalued flats past 40, because real prices hold up through the middle years and then fall faster as the remaining lease drops below about 60 years: buyers can use less CPF, banks lend less, and the next buyer pool shrinks.

**The fix.** The age slope may bend every 5 years from 10 to 55. Columns `age_over_10` … `age_over_55` count the years past each age (0 before it), so each 5-year band gets its own yearly loss, **learned from every past sale at that age** with size, storey, town, location, flat type and the market level held constant. No decline rate is assumed; history sets it. With the curve, every age band's bias is within ±$2k, and the error for 50+ flats halved ($102k → $52k).

**What history says** (model F, all years; $k, same flat in the same place and market):

| Age | Value vs a new flat | Yearly loss over the next 5 years | Same, sales since 2017 only | Straight line (D) |
|---|---|---|---|---|
| 0 | 0 | −2.3 | −4.3 | −3.1 |
| 10 | −23 | −5.2 | −10.9 | −3.1 |
| 20 | −86 | +3.1 | −1.1 | −3.1 |
| 30 | −88 | −6.6 | −2.7 | −3.1 |
| 35 | −121 | −8.4 | −7.7 | −3.1 |
| **40** | −163 | **−12.8** | −10.8 | −3.1 |
| **45** | −227 | **−13.4** | −12.8 | −3.1 |
| **50** | −294 | **−13.9** | −12.7 | −3.1 |
| **55** | −364 | **−16.6** | **−22.3** | −3.1 |
| 60 (oldest flat sold) | −447 | −16.6 (extrapolated) | −22.3 (extrapolated) | −3.1 |

- Past 40, each year costs **$13–17k**: about 5× a new flat's yearly loss ($2.3k) and about twice the rate at 10–20 years — the sharp decline is measured, not assumed.
- Since 2017 the curve is steeper at almost every age, consistent with buyers becoming more lease-conscious.
- **The hump at 20–25 years** (a small rise with age) is not a flat getting younger. It most likely reflects block upgrading (HIP / MUP, done around the 20–30-year mark) and the larger 1980s–90s flat designs that sell at that age.
- **Beyond 60 years the curve is extrapolated**: the oldest flat ever sold was 60, so a 2036 forecast for a flat that is 55 today (65 then) continues the last slope. Plausible as loan and CPF limits tighten, but unconfirmed by any sale; the uncertainty there is wider than the average ±$64k.

**On the page**, the flat ages one year per sale year (`age = age now + (sale year − 2026)`, i.e. the remaining lease falls by the same amount), and each year costs what history says it costs at that age. From 2026 to 2036, a flat aged 10 today loses about $63k to ageing (10 → 20); a flat aged 38 today loses about $121k (38 → 48), against $31k for both on the straight line. The calculation line shows the age term as "age N, lease-decay curve". The 13 other drivers keep their straight age line. `hdb_location_model.py` uses the curve on the page only if its back-test beats model D.

#### What the model cannot see
- **Renovation and unit condition.** Two 40-year-old flats in the same block can sell $50–100k apart if one is fully renovated. HDB's resale data records no interior condition, so this stays in the error: even after the age curve, the miss is 11% of the price for new flats and 13–15% for flats aged 30–49.
- **Unit position**: corner unit, facing, view, distance to the lift or chute (the data only gives a storey range).
- **Block upgrading** (HIP / MUP / LUP): HDB publishes the upgraded blocks, so this could be added as a future feature.

#### MRT station table (`mrt/mrt_stations_corrected.csv`, 184 stations)
Built from my own timeline (`mrt_station_phase_timeline_master_v4.csv`) and OneMap geocodes, with two kinds of fixes. These errors also affect the MRT-at-sale-date columns of the geocoded master table (V3F): in 2010 it put Pasir Ris flats 3.4 km from the nearest open MRT (Simei), when Pasir Ris station had been open since 1989. With the corrected table, the 2010 medians are 0.7–1.2 km for Clementi, Jurong East, Pasir Ris, Tampines and Woodlands.
- *Opening dates.* The timeline listed many interchanges only under their newer line (Jurong East 2028, Clementi and Pasir Ris 2032, Tampines 2017, Woodlands 2020, Orchard 2022) and gave whole lines one placeholder date (Admiralty–Yew Tee shown as 1987, opened 1996; Choa Chu Kang and Bukit Batok 1990; Boon Lay 1990; Buangkok 2006; Woodleigh 2011; most Circle Line stations 2010–11, not 2009). Every NSL, EWL, Changi branch, NEL and Circle Line station now takes its own first opening date from Wikipedia's station list (`mrt/legacy_lines_wikipedia.csv`; 5 dates blank on that list are filled from their section's opening and marked). DTL, TEL, JRL and CRL keep the timeline's dates. Announcement dates are the timeline's (Expo takes the Changi Airport branch's). "Jurong Spur" in the timeline is a placeholder, not a station, and is left out.
- *Coordinates.* Orchard, Tampines and Punggol were geocoded to Orchard Boulevard, Tampines East and Punggol Coast (0.9–1.4 km away); West Coast and Serangoon North to a church and an animal clinic; 20 more (8 OneMap NOT_FOUND, 12 missing from the reference) had none. All now come from each station's Wikipedia page (`mrt/station_coords_fetched.csv`, with source links). Riviera's point is probably the existing LRT station; Elias and Jurong Town Hall are only accurate to about 100 m.

#### Blocks
`hdb_block_lookup_from_V3F.csv` (9,748 blocks, from the geocoded master table) is joined to every sale from 2001 by block + street. The first join matched 98.9%; the misses were two groups:
- **90 demolished / SERS blocks** (no sale after 2012) — e.g. Rochor Centre (Rochor Rd 1–4), Tanglin Halt, Ghim Moh Rd, Clementi Ave 1 blocks 401–409, Redhill Cl, Boon Lay Dr 167–172. OneMap only returns buildings that still exist, so they had no coordinates. `fill_missing_blocks.py` gives each the location of the surviving block on the same street with the closest block number (flagged approximate, about 100 m); 84 filled this way.
- **220 new blocks** first resold in 2024–26 after their 5-year minimum occupation period (e.g. 82B Circuit Rd, St. George's Lane, Canberra St), built after the master table. All 220 geocoded with OneMap (block number must match exactly). Their CBD, mall and school distances were first copied from the nearest existing block; the check below showed that this was too rough in new estates, so they are now calculated from each block's own coordinates. MRT distances are always recomputed from the coordinates.

6 long-demolished blocks (Kg Bahru Hill, Jln Pasar Baru; 39 sales) stay out. **Match rate: 666,252 of 666,291 sales (100.0%).**

#### How the master table was geocoded
The block lookup comes from an earlier stage of this project (the HDB master table, versions V3B to V3F, built in Google Colab):
- **Block coordinates:** every HDB address was geocoded with the **OneMap Search API** (Singapore Land Authority), merged by postal code first and through a saved geocode cache, so each address is looked up only once. The first pass matched about 91%; staged recovery of the cache matches and a re-run of the true leftovers brought it to full coverage.
- **Areas:** URA subzone, planning area, region and district come from **point-in-polygon** matching of each block's coordinates against the official boundary files.
- **Distances:** straight-line (haversine) distance from each block to the nearest point in three reference layers: MRT stations (`mrt_reference_current_plus_2030.xlsx`, now replaced by the corrected table above), **shopping malls**, and **primary schools**. The CBD distance is to a point beside Raffles Place.
- **"High-demand" primary schools** are the **Phase 2B** schools of the P1 registration exercise (the `…_SCHOOL_POINT_2B_ONLY` version of the master table), with 1 km and 2 km flags; the page uses the 1 km flag.
- **Known simplification:** malls and schools are placed where they are today; relocated schools and malls opened after a sale are not time-adjusted (see Limitations).

#### How the geocoding was checked (`check_block_lookup.py`)
The CBD, mall and popular-school columns come from the geocoded master table and are used as they are (MRT is rebuilt for every sale month, see above). To make sure they can be trusted, every block was tested in five ways, with no paid map service:

| # | Check | How | Result (9,957 blocks) |
|---|---|---|---|
| 1 | **CBD distance** | recalculated from each block's latitude/longitude, and the CBD point that best fits the column was found | the column is straight-line distance to a point **61 m from Raffles Place**; typical miss **1 m** |
| 2 | **School flag** | "within 1 km of a popular school" must be 1 exactly when the school distance is 1 km or less | **0** disagreements |
| 3 | **Distance kind** | column ÷ straight-line distance | **1.00**: straight-line, not road distance |
| 4 | **Mall and school positions** | each block names its nearest mall and school with a distance, so the position of each of the **41 malls and 75 schools** can be worked out from all the blocks that name it (like locating a phone from several masts); blocks that do not fit, or where another mall/school is clearly nearer, are flagged | typical miss **0.000 km**; **0** blocks with a nearer mall or school than the one named |
| 5 | **Neighbours** | two blocks under 150 m apart naming the same mall cannot differ by much more than 150 m in distance to it (triangle rule) | **0** pairs break it |

**What the check found, and the fix.** On the first run, **52 blocks (0.5%)** failed checks 1, 4 or 5, and **every one was a block added by `fill_missing_blocks.py`**, not an original block: mostly new BTO blocks in Punggol, Sengkang and Toa Payoh, whose distances had been copied from an existing block too far away (e.g. 422B Northshore Dr, 0.9 km off on CBD distance). `fix_filled_blocks.py` recalculated the CBD, mall and school columns of all 222 filled blocks from their own coordinates, using the CBD point and the 41 mall / 75 school positions worked out from the original blocks. The original blocks were not changed (a `.bak` copy is kept). **After the fix: 0 of 9,957 blocks flagged.** The back-test stayed at $64.2k, as these blocks have few resales so far, but the page now shows the right distances for them.

**Independent cross-check with OneMap** (`check_block_lookup.py --onemap`). Every mall and school name was looked up on OneMap and the distances recalculated from OneMap's positions. 116 of 118 names were found and almost all agree; the differences come from OneMap's search, not the table: "Valley Point" matched *RV Point* (1.7 km away), "JCube" matched *Bugis Cube*, and several schools matched a tuition centre "@" the school (same site, 60–90 m). One label is under review: the 489 blocks naming *Hougang Mall* are all consistent with one mall position, about 1 km from OneMap's Hougang Mall, so the distances are sound but the name may refer to a neighbouring mall.

### Limitations
- Mall and school distances use today's malls and schools, so older sales get some credit for malls built later.
- Renovation, unit position and block upgrading are not in the data (see above).
- The age curve beyond 60 years is extrapolated; the 20–25-year hump reflects upgrading and flat design, not age itself.
- Market timing remains the largest error; one driver at a time; apart from the age curve every slope is a straight line; town effects are fixed.
- The QE group has only two examples (four without QE); the 2020 case also includes BTO construction delays.
- Policy rounds close together (e.g. Jan, Jun, Aug 2013) share the credit.
- Measured effects are associations from past data, not proof of cause. Use the back-test MAE (about ±$64k, about 11% of the price, for the location model) as the uncertainty around any single flat's future price; errors grow the further ahead the forecast goes.

## Data (prices and drivers from data.gov.sg)
- HDB resale flat prices — 5 datasets, Jan 1990 – Oct 2026
- Median monthly household employment income incl. employer CPF (SingStat) — 2000–2025
- URA private residential property price index, All Residential — quarterly, 1975–2026
- Per capita GDP in chained 2015 dollars (SingStat) — 1960–2025
- Singapore Overnight Rate Average, SORA (MAS) — monthly, 2005–2026
- BTO units launched per year — added up from a project list (town, project, units, launch date), 2001–2025 (`bto-2001-2024_with_RFS_WIS_residual_2000_2004_reconstructed.xlsx`)
- Private residential pipeline supply at Q4, EC excluded (URA via data.gov.sg), 1995–2026 (`Singapore_Private_Residential_Supply_Definitive_Merged_1995_2026_EC_History.xlsx`)
- MRT stations: own timeline + OneMap geocodes, corrected with Wikipedia opening dates and coordinates (`mrt/`)
- Block locations: own HDB master table geocoded with OneMap, with URA boundaries by point-in-polygon and distances to MRT, malls and Phase 2B primary schools (`hdb_block_lookup_from_V3F.csv`); new blocks filled with OneMap; checked block by block (`check_block_lookup.py`, 0 flags)
- Policy rounds and global events: `policy_events.csv` and `global_events.csv` (dates, descriptions and sources per row; edit them to add or correct rows)

## Files
| File | What it does |
|---|---|
| `hdb_resale_1990_2026.py` | Downloads the 5 resale datasets, combines them, fits the plane for each year |
| `hdb_pairs.py` | Fits the 5 input-pair planes → `hdb_pairs.js` |
| `hdb_drivers_model.py` | Downloads the 4 macro tables, reads the 2 supply workbooks (in `hdb_data/`), fits and back-tests each driver model, measures policy/event effects on actual prices → `hdb_drivers.js` and `hdb_data/macro_annual.csv` |
| `policy_events.csv` | 30 policy rounds: announce and effective dates, segment, direction, intensity, instruments, description, source, confidence |
| `global_events.csv` | 19 global and local shocks: start and end dates, category, region, relevance to Singapore property |
| `fill_missing_blocks.py` | Splits the unmatched blocks into demolished and new; fills demolished ones from a surviving block on the same street and geocodes new ones with OneMap → `hdb_data/hdb_block_lookup_filled.csv` and `hdb_data/filled_blocks_report.csv` |
| `check_block_lookup.py` | Checks the CBD, mall and school columns of the block lookup (5 checks above; `--onemap` adds the OneMap cross-check) → `hdb_data/block_lookup_check.csv` and `hdb_data/mall_school_locations.csv`. Read-only |
| `fix_filled_blocks.py` | Recalculates the CBD, mall and school columns of the filled blocks from their own coordinates, using the positions found by `check_block_lookup.py` (keeps a `.bak` copy) |
| `hdb_location_model.py` | Joins blocks to sales, rebuilds MRT features for each sale month, fits the lease-decay curve, back-tests models A–F, prints the age curve and bias by age, writes the best model with every block and station → `hdb_location.js` |
| `mrt/` | Corrected station table, the script that builds it, and its two source tables (Wikipedia opening dates and coordinates) |
| `*.html` | The three pages; `index.html` opens the explorer |

## Rebuild
```
conda activate dsai-m3
python hdb_resale_1990_2026.py   # about 5-10 minutes (data.gov.sg rate limit)
python hdb_pairs.py
python hdb_drivers_model.py
python hdb_location_model.py     # needs hdb_data/hdb_block_lookup_from_V3F.csv and hdb_data/mrt_stations_corrected.csv
```
To refill the block lookup after new resale data: delete `hdb_data/hdb_block_lookup_filled.csv`, run `hdb_location_model.py` (it lists the unmatched blocks), then `fill_missing_blocks.py`, `check_block_lookup.py`, `fix_filled_blocks.py`, `check_block_lookup.py` again (it should report 0 flags), and finally `hdb_location_model.py`.
Downloaded data stays in `hdb_data/`, which is kept out of the repo by `.gitignore`.
